package com.studylock.companion

import android.accessibilityservice.AccessibilityService
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.SystemClock
import android.provider.Settings
import android.telecom.TelecomManager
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

/**
 * True while a session is live, uninstall guard was requested, but Device Admin
 * is not active yet. During this window the system Device Admin consent UI must
 * stay reachable; Settings/uninstall stay blocked once admin is on.
 */
internal fun Context.adminSetupPending(): Boolean {
    val prefs = focusPrefs()
    if (!prefs.getBoolean("monitoring_active", false)) return false
    if (!prefs.getBoolean("request_admin", false)) return false
    return !adminEnabled()
}

/** Settings / uninstall / admin surfaces blocked mid-session (after admin is on). */
internal fun isEscapeSurface(pkg: String): Boolean {
    if (pkg.isBlank()) return false
    val p = pkg.lowercase()
    if (p == "com.android.settings" || p.startsWith("com.android.settings.")) return true
    if (p.contains("settings") && (p.startsWith("com.samsung.") || p.startsWith("com.miui.") ||
            p.startsWith("com.coloros.") || p.startsWith("com.oplus.") ||
            p.startsWith("com.huawei.") || p.startsWith("com.oneplus.") ||
            p.startsWith("com.vivo.") || p.startsWith("com.realme."))) return true
    if (p.contains("packageinstaller")) return true
    if (p.contains("deviceadmin") || p.contains("device_admin")) return true
    if (p == "com.google.android.packageinstaller") return true
    if (p.contains("permissioncontroller")) return true
    return false
}

/** Surfaces used only to grant Device Admin — allowed while adminSetupPending(). */
internal fun isDeviceAdminConsentSurface(pkg: String): Boolean {
    if (pkg.isBlank()) return false
    val p = pkg.lowercase()
    if (p.contains("deviceadmin") || p.contains("device_admin")) return true
    if (p == "com.android.settings" || p.startsWith("com.android.settings.")) return true
    if (p.contains("settings") && (p.startsWith("com.samsung.") || p.startsWith("com.miui.") ||
            p.startsWith("com.coloros.") || p.startsWith("com.oplus.") ||
            p.startsWith("com.huawei.") || p.startsWith("com.oneplus.") ||
            p.startsWith("com.vivo.") || p.startsWith("com.realme."))) return true
    return false
}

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
        if (expireOfflineSession()) return
        val session = CompanionService.running
        val prefs = focusPrefs()
        val mode = prefs.getString("focus_mode", "")
        if (mode != StudyRules.LIST || !prefs.getBoolean("monitoring_active", false)) return
        val pkg = event.packageName?.toString() ?: return
        if (accepts(pkg)) {
            if (pkg in prefs.getStringSet("focus_apps", emptySet()).orEmpty() ||
                pkg == PhonePolicy.GOOGLE || pkg == packageName) session?.studyReturned()
            return
        }
        if (!StudyRules.redirect(prefs.getBoolean("monitoring_active", false), mode,
                packageManager.getLaunchIntentForPackage(pkg) != null, false)) return
        val sent = performGlobalAction(GLOBAL_ACTION_HOME)
        val now = SystemClock.elapsedRealtime()
        if (now - lastNotice < 1200L) return
        lastNotice = now
        prefs.edit().putInt("interruptions", prefs.getInt("interruptions", 0) + 1).apply()
        session?.guardAttempt()
        val msg = when {
            isEscapeSurface(pkg) -> "Settings locked during focus · wait for the timer"
            sent -> "Outside your study list · return to StudyLock"
            else -> "Could not return Home · open StudyLock"
        }
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }
}

internal fun android.content.SharedPreferences.endSession() {
    edit().remove("session_url").remove("deadline_ms").remove("contact_ms").remove("flow_clock").remove("clock_boot")
        .remove(SessionPassword.KEY).remove("session_id")
        .putBoolean("monitoring_active", false)
        .putBoolean("pin_request_attempted", false)
        .putBoolean("return_required", false)
        .putBoolean("reader_only", false).apply()
}

internal fun Context.accepts(pkg: String): Boolean {
    val prefs = focusPrefs()
    if (prefs.getString("focus_mode", "") != StudyRules.LIST) return false
    val monitoring = prefs.getBoolean("monitoring_active", false)
    // Always allow StudyLock itself so the user can finish admin setup and use the app.
    if (pkg == packageName) return true
    // While Device Admin consent is still outstanding, allow the system admin prompt.
    // Package installer stays blocked so uninstall is not opened during that window.
    if (monitoring && isEscapeSurface(pkg)) {
        if (adminSetupPending() && isDeviceAdminConsentSurface(pkg) &&
            !pkg.lowercase().contains("packageinstaller")) {
            return true
        }
        return false
    }
    return StudyRules.accepted(
        pkg,
        prefs.getStringSet("focus_apps", emptySet()).orEmpty(),
        pkg == packageName || pkg == homePackage() || isSystemPackage(pkg),
    )
}

internal fun Context.isSystemPackage(pkg: String): Boolean {
    if (pkg.isBlank()) return false
    if (isEscapeSurface(pkg)) return false

    val defaultIme = runCatching {
        Settings.Secure.getString(contentResolver, Settings.Secure.DEFAULT_INPUT_METHOD)
            ?.let { ComponentName.unflattenFromString(it)?.packageName }
    }.getOrNull()
    val defaultDialer = runCatching {
        (getSystemService(Context.TELECOM_SERVICE) as? TelecomManager)?.defaultDialerPackage
    }.getOrNull()

    val systemPackages = setOf(
        "com.android.systemui",
        "com.android.dialer", "com.google.android.dialer", "com.android.phone",
        "com.android.incallui", "com.android.emergency", "com.google.android.gms",
        "com.samsung.android.honeyboard", "com.sec.android.inputmethod",
        "com.samsung.android.dialer", "com.samsung.android.app.telephonyui",
        "com.miui.inputmethod", "com.coloros.ime", "com.oplus.ime",
        "com.vivo.ime", "com.huawei.android.inputmethod", "com.huawei.inputmethod",
        "com.lge.ime", "com.sonyericsson.textinput.uxp", "com.asus.ime",
        "com.google.android.inputmethod.latin", "com.android.inputmethod.latin",
    )
    return pkg in systemPackages ||
        pkg.startsWith("com.android.inputmethod.") ||
        pkg == defaultIme ||
        pkg == defaultDialer
}
