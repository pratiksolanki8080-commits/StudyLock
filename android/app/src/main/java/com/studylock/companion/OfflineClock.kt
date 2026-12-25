package com.studylock.companion

import android.content.Context
import android.content.SharedPreferences
import android.os.SystemClock
import android.provider.Settings
import org.json.JSONObject

/** The PC supplies a duration. Only Android monotonic time advances it between replies. */
internal data class OfflineClock(
    val deadline: Long, val contact: Long, val flow: Boolean, val boot: Int
) {
    fun online(now: Long) = contact >= 0 && now - contact in 0L..8000L
    fun remaining(now: Long) = (deadline - now).coerceAtLeast(0L)
    fun expired(now: Long, currentBoot: Int) =
        (boot >= 0 && currentBoot >= 0 && currentBoot != boot) ||
            (!online(now) && remaining(now) == 0L)

    companion object {
        fun initial(now: Long, minutes: Int, boot: Int) =
            OfflineClock(now + minutes.coerceIn(1, 240) * 60000L, -1, false, boot)

        fun sync(data: JSONObject, now: Long, minutes: Int, boot: Int): OfflineClock {
            require(data.getBoolean("ok"))
            val serverTime = data.getDouble("now_unix")
            require(serverTime.isFinite() && serverTime > 0)
            val mode = data.getString("mode")
            val duration = when (mode) {
                "flowtime" -> minutes.coerceIn(1, 240) * 60000L
                "countdown" -> {
                    val seconds = data.getDouble("end_unix") - serverTime
                    require(seconds.isFinite())
                    (seconds.coerceIn(0.0, 86400.0) * 1000).toLong()
                }
                else -> error("Unknown session mode")
            }
            return OfflineClock(now + duration, now, mode == "flowtime", boot)
        }
    }
}

// The boot ID cannot change during this process. Cache it to avoid calls per window event.
@Volatile private var cachedBoot: Int? = null
internal fun Context.bootCounter() = cachedBoot ?: runCatching {
    Settings.Global.getInt(contentResolver, Settings.Global.BOOT_COUNT, -1)
}.getOrDefault(-1).also { cachedBoot = it }
internal fun SharedPreferences.clock() = OfflineClock(
    getLong("deadline_ms", 0), getLong("contact_ms", -1), getBoolean("flow_clock", false), getInt("clock_boot", -1)
)
internal fun SharedPreferences.Editor.saveClock(clock: OfflineClock) =
    putLong("deadline_ms", clock.deadline).putLong("contact_ms", clock.contact)
        .putBoolean("flow_clock", clock.flow).putInt("clock_boot", clock.boot)

internal fun Context.expireOfflineSession(): Boolean {
    val prefs = focusPrefs()
    if (!prefs.getBoolean("monitoring_active", false)) return false
    val clock = prefs.clock()
    val now = SystemClock.elapsedRealtime()
    if (!clock.expired(now, bootCounter())) return false
    finishPhoneSession()
    return true
}

internal fun Context.finishPhoneSession() {
    focusPrefs().endSession()
    releaseAdmin()
    sendBroadcast(android.content.Intent(CompanionService.ACTION_SESSION_ENDED).setPackage(packageName))
    stopService(android.content.Intent(this, CompanionService::class.java))
}
