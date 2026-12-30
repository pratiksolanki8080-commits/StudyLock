package com.studylock.companion

import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.InetAddress
import java.net.SocketTimeoutException
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

internal object PcDiscovery {
    private val hex32 = Regex("[0-9a-f]{32}")

    private fun mac(token: String, kind: String, nonce: String): String {
        require(hex32.matches(token) && hex32.matches(nonce))
        val key = token.chunked(2).map { it.toInt(16).toByte() }.toByteArray()
        return Mac.getInstance("HmacSHA256").run {
            init(SecretKeySpec(key, "HmacSHA256"))
            doFinal("StudyLock/1/$kind/$nonce".toByteArray(Charsets.US_ASCII))
                .joinToString("") { "%02x".format(it.toInt() and 255) }
        }
    }

    fun request(token: String, nonce: String) = "SL1 $nonce ${mac(token, "find", nonce)}"

    fun validReply(token: String, nonce: String, reply: String): Boolean =
        runCatching {
            MessageDigest.isEqual(
                "SL1 $nonce ${mac(token, "here", nonce)}".toByteArray(Charsets.US_ASCII),
                reply.toByteArray(Charsets.US_ASCII)
            )
        }.getOrDefault(false)

    fun broadcast(address: Inet4Address, prefix: Int): InetAddress? {
        if (prefix !in 1..30) return null
        val bytes = address.address
        for (i in 0..3) {
            val bits = (prefix - 8 * i).coerceIn(0, 8)
            bytes[i] = (bytes[i].toInt() or (255 ushr bits)).toByte()
        }
        return InetAddress.getByAddress(bytes)
    }

    fun sameSubnet(a: InetAddress, b: InetAddress, prefix: Int): Boolean {
        val left = a.address
        val right = b.address
        if (left.size != right.size || prefix !in 1..(left.size * 8)) return false
        return left.indices.all { i ->
            val bits = (prefix - 8 * i).coerceIn(0, 8)
            val mask = 255 xor (255 ushr bits)
            ((left[i].toInt() xor right[i].toInt()) and mask) == 0
        }
    }

    // The caller owns the socket and optionally binds it to the Wi-Fi network.
    // Use a fixed time budget even if a LAN peer continuously sends packets.
    fun find(socket: DatagramSocket, targets: List<InetAddress>, port: Int, token: String): InetAddress? {
        if (!hex32.matches(token) || port !in 1..65535) return null
        val nonce = ByteArray(16).also { SecureRandom().nextBytes(it) }
            .joinToString("") { "%02x".format(it.toInt() and 255) }
        val data = request(token, nonce).toByteArray(Charsets.US_ASCII)
        socket.broadcast = true
        targets.distinct().forEach {
            runCatching { socket.send(DatagramPacket(data, data.size, it, port)) }
        }
        val deadline = System.nanoTime() + 900_000_000L
        val reply = DatagramPacket(ByteArray(256), 256)
        while (true) {
            val remaining = (deadline - System.nanoTime()) / 1_000_000L
            if (remaining <= 0) return null
            socket.soTimeout = remaining.toInt().coerceAtLeast(1)
            reply.length = 256
            try {
                socket.receive(reply)
            } catch (_: SocketTimeoutException) {
                return null
            }
            if (reply.port == port && reply.address is Inet4Address &&
                validReply(token, nonce, String(reply.data, 0, reply.length, Charsets.US_ASCII))) {
                return reply.address
            }
        }
    }
}
