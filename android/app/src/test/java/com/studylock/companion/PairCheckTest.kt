package com.studylock.companion

import java.net.InetAddress
import java.net.ServerSocket
import org.junit.Assert.assertEquals
import org.junit.Test

class PairCheckTest {
    @Test fun restartedDesktopRejectsOldLinkAndDoesNotFollowRedirects() {
        val server = ServerSocket(0, 8, InetAddress.getByName("127.0.0.1"))
        val endpoint = "http://127.0.0.1:${server.localPort}/api/state?t="
        val worker = kotlin.concurrent.thread(isDaemon = true) {
            while (!server.isClosed) {
                val socket = try { server.accept() } catch (_: java.net.SocketException) { break }
                socket.use {
                    it.soTimeout = 3000
                    val input = it.getInputStream().bufferedReader()
                    val key = input.readLine().substringAfter("?t=").substringBefore(" ")
                    while (!input.readLine().isNullOrEmpty()) { /* consume headers */ }
                    val status = when (key) {
                        "old" -> "403 Forbidden"
                        "redirect" -> "302 Found\r\nLocation: ${endpoint}fresh"
                        else -> "200 OK"
                    }
                    val body = if (key == "bad") "oops" else
                        """{"ok":true,"ended":${key == "end"},"mode":"countdown","now_unix":10,"end_unix":20}"""
                    val reply = "HTTP/1.1 $status\r\nConnection: close\r\nContent-Length: ${body.length}\r\n\r\n$body"
                    it.getOutputStream().write(reply.toByteArray())
                }
            }
        }
        try {
            assertEquals(PairCheck.EXPIRED, checkPairing(endpoint + "old"))
            assertEquals(PairCheck.EXPIRED, checkPairing(endpoint + "end"))
            assertEquals(PairCheck.INVALID, checkPairing(endpoint + "redirect"))
            assertEquals(PairCheck.INVALID, checkPairing(endpoint + "bad"))
            var suggestion: OfflineClock? = null
            assertEquals(PairCheck.READY, checkPairing(endpoint + "fresh") { suggestion = it })
            assertEquals(10000L, suggestion?.deadline)
        } finally {
            server.close()
            worker.join(3000)
        }
        assertEquals(PairCheck.UNREACHABLE, checkPairing(endpoint + "fresh"))
    }
}
