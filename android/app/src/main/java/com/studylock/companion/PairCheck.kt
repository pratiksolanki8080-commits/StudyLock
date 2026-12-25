package com.studylock.companion

import java.net.HttpURLConnection
import java.net.URL
import org.json.JSONObject

internal enum class PairCheck { READY, EXPIRED, UNREACHABLE, INVALID }

// Called on a worker before starting a new session. Never send a heartbeat or
// follow redirects with the pairing token. A running offline session is independent.
internal fun checkPairing(endpoint: String, onReady: (OfflineClock) -> Unit = {}): PairCheck = try {
    val connection = URL(endpoint).openConnection() as HttpURLConnection
    try {
        connection.connectTimeout = 2500
        connection.readTimeout = 2500
        connection.instanceFollowRedirects = false
        connection.useCaches = false
        when (connection.responseCode) {
            401, 403, 410 -> PairCheck.EXPIRED
            200 -> {
                val reply = connection.inputStream.use { it.readNBytesCompat(512 * 1024) }
                val state = JSONObject(reply)
                when {
                    !state.getBoolean("ok") -> PairCheck.INVALID
                    state.getBoolean("ended") -> PairCheck.EXPIRED
                    else -> {
                        val suggestion = OfflineClock.sync(state, 0, 1, 0)
                        if (suggestion.deadline <= 0) PairCheck.EXPIRED
                        else {
                            onReady(suggestion)
                            PairCheck.READY
                        }
                    }
                }
            }
            else -> PairCheck.INVALID
        }
    } finally {
        connection.disconnect()
    }
} catch (_: java.io.IOException) {
    PairCheck.UNREACHABLE
} catch (_: Exception) {
    PairCheck.INVALID
}

private fun java.io.InputStream.readNBytesCompat(limit: Int): String {
    val bytes = java.io.ByteArrayOutputStream()
    val chunk = ByteArray(8192)
    while (true) {
        val n = read(chunk)
        if (n < 0) break
        require(bytes.size() + n <= limit)
        bytes.write(chunk, 0, n)
    }
    return bytes.toString("UTF-8")
}
