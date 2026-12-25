package com.studylock.companion

import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import org.junit.Assert.assertEquals
import org.junit.Test

class PairCheckTest {
    @Test fun restartedDesktopRejectsOldLinkAndDoesNotFollowRedirects() {
        val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        val endpoint = "http://127.0.0.1:${server.address.port}/api/state?t="
        server.createContext("/api/state") { exchange ->
            val key = exchange.requestURI.query
            val status = when (key) {
                "t=old" -> 403
                "t=redirect" -> 302
                else -> 200
            }
            if (status == 302) exchange.responseHeaders.add("Location", endpoint + "fresh")
            val body = if (key == "t=bad") "oops" else
                """{"ok":true,"ended":${key == "t=end"},"mode":"countdown","now_unix":10,"end_unix":20}"""
            exchange.sendResponseHeaders(status, body.length.toLong())
            exchange.responseBody.use { it.write(body.toByteArray()) }
        }
        server.start()
        try {
            assertEquals(PairCheck.EXPIRED, checkPairing(endpoint + "old"))
            assertEquals(PairCheck.EXPIRED, checkPairing(endpoint + "end"))
            assertEquals(PairCheck.INVALID, checkPairing(endpoint + "redirect"))
            assertEquals(PairCheck.INVALID, checkPairing(endpoint + "bad"))
            assertEquals(PairCheck.READY, checkPairing(endpoint + "fresh"))
        } finally {
            server.stop(0)
        }
        assertEquals(PairCheck.UNREACHABLE, checkPairing(endpoint + "fresh"))
    }
}
