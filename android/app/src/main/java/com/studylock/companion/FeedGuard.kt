package com.studylock.companion

import android.accessibilityservice.AccessibilityService
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.accessibility.AccessibilityEvent
import android.widget.Toast

/** Separate opt-in service. App-only blocking never requires window content access. */
class FeedGuard : AccessibilityService() {
    companion object {
        var connected = false
            private set
    }
    private val handler = Handler(Looper.getMainLooper())
    private var queued = false
    private var lastBlock = -2000L

    override fun onServiceConnected() { connected = true }
    override fun onDestroy() {
        connected = false
        handler.removeCallbacksAndMessages(null)
        super.onDestroy()
    }
    override fun onInterrupt() = Unit

    private fun enabled(): Boolean = focusPrefs().let {
        it.getBoolean("monitoring_active", false) && it.getString("focus_mode", "") == StudyRules.LIST &&
            it.getBoolean("block_feeds", false) && CompanionService.running != null
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        if (queued || !enabled()) return
        queued = true
        handler.postDelayed({
            queued = false
            if (!enabled() || SystemClock.elapsedRealtime() - lastBlock < 900L) return@postDelayed
            val root = rootInActiveWindow ?: return@postDelayed
            val pkg = root.packageName?.toString() ?: return@postDelayed
            if (PhonePolicy.markers(pkg).any { id ->
                root.findAccessibilityNodeInfosByViewId("$pkg:id/$id").any { it.isVisibleToUser }
            }) {
                lastBlock = SystemClock.elapsedRealtime()
                if (!performGlobalAction(GLOBAL_ACTION_BACK)) performGlobalAction(GLOBAL_ACTION_HOME)
                val prefs = focusPrefs()
                prefs.edit().putInt("interruptions", prefs.getInt("interruptions", 0) + 1).apply()
                Toast.makeText(this, "Short videos paused · study time", Toast.LENGTH_SHORT).show()
            }
        }, 180)
    }
}
