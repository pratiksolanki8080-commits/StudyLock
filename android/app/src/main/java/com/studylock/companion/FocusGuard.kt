package com.studylock.companion

import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.SystemClock
import android.view.accessibility.AccessibilityEvent
import android.widget.Toast

internal fun Context.focusPrefs() = getSharedPreferences("studylock", Context.MODE_PRIVATE)

internal fun Context.homePackage() = packageManager.resolveActivity(
    Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME),
    android.content.pm.PackageManager.MATCH_DEFAULT_ONLY
)?.activityInfo?.packageName

internal fun Context.browserPackages() = packageManager.queryIntentActivities(
    Intent(Intent.ACTION_VIEW, Uri.parse("https://example.invalid/"))
        .addCategory(Intent.CATEGORY_BROWSABLE), 0
).map { it.activityInfo.packageName }.toSet()

class FocusGuard : AccessibilityService() {
    companion object {
        var connected = false
            private set
    }
    private var lastNotice = 0L
    override fun onServiceConnected() { connected = true }
    override fun onDestroy() {
        connected = false
        super.onDestroy()
    }
    override fun onInterrupt() = Unit

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        if (event?.eventType != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) return
        val session = CompanionService.running ?: return
        val prefs = focusPrefs()
        val mode = prefs.getString("focus_mode", "")
        if (mode != StudyRules.LIST) return
        val pkg = event.packageName?.toString() ?: return
        if (session.accepts(pkg)) {
            if (pkg in prefs.getStringSet("focus_apps", emptySet()).orEmpty() ||
                pkg == PhonePolicy.GOOGLE || pkg == packageName) session.studyReturned()
            return
        }
        if (!StudyRules.redirect(prefs.getBoolean("monitoring_active", false), mode,
                packageManager.getLaunchIntentForPackage(pkg) != null, false)) return
        val sent = performGlobalAction(GLOBAL_ACTION_HOME)
        val now = SystemClock.elapsedRealtime()
        if (now - lastNotice < 1200L) return
        lastNotice = now
        prefs.edit().putInt("interruptions", prefs.getInt("interruptions", 0) + 1).apply()
        session.guardAttempt()
        Toast.makeText(this, if (sent) "Outside your study list · return to StudyLock"
            else "Could not return Home · open StudyLock", Toast.LENGTH_SHORT).show()
    }
}

internal fun android.content.SharedPreferences.endSession() {
    edit().remove(SessionPassword.KEY).remove("session_id")
        .putBoolean("monitoring_active", false)
        .putBoolean("pin_request_attempted", false)
        .putBoolean("return_required", false)
        .putBoolean("reader_only", false).apply()
}
