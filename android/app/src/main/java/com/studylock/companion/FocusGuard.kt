package com.studylock.companion

import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.content.ComponentName
import android.provider.Settings
import android.telecom.TelecomManager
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
        if (expireOfflineSession()) return
        val session = CompanionService.running
        val prefs = focusPrefs()
        val mode = prefs.getString("focus_mode", "")
        if (mode != StudyRules.LIST || !prefs.getBoolean("monitoring_active", false)) return
        val pkg = event.packageName?.toString() ?: return
        if (pkg == AdminConsent.pendingPackage) return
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
        Toast.makeText(this, if (sent) "Outside your study list · return to StudyLock"
            else "Could not return Home · open StudyLock", Toast.LENGTH_SHORT).show()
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
    return StudyRules.accepted(pkg, prefs.getStringSet("focus_apps", emptySet()).orEmpty(),
        pkg == packageName || pkg == "com.android.settings" ||
            pkg == homePackage() || isSystemPackage(pkg))
}

internal fun Context.isSystemPackage(pkg: String): Boolean {
    if (pkg.isBlank()) return false

    // Android reports the active keyboard and default dialer through system APIs.
    // These vary by OEM and are safer to discover than to guess from package names.
    val defaultIme = runCatching {
        Settings.Secure.getString(contentResolver, Settings.Secure.DEFAULT_INPUT_METHOD)
            ?.let { ComponentName.unflattenFromString(it)?.packageName }
    }.getOrNull()
    val defaultDialer = runCatching {
        (getSystemService(Context.TELECOM_SERVICE) as? TelecomManager)?.defaultDialerPackage
    }.getOrNull()

    val systemPackages = setOf(
        "com.android.systemui",
        "com.android.permissioncontroller", "com.google.android.permissioncontroller",
        "com.android.packageinstaller", "com.google.android.packageinstaller",
        "com.android.dialer", "com.google.android.dialer", "com.android.phone",
        "com.android.incallui", "com.android.emergency", "com.google.android.gms",
        // Common OEM keyboard and telephony UI packages. Active defaults are also
        // recognised dynamically above, including third-party replacement keyboards.
        "com.samsung.android.honeyboard", "com.sec.android.inputmethod",
        "com.samsung.android.dialer", "com.samsung.android.app.telephonyui",
        "com.miui.inputmethod", "com.coloros.ime", "com.oplus.ime",
        "com.vivo.ime", "com.huawei.android.inputmethod", "com.huawei.inputmethod",
        "com.lge.ime", "com.sonyericsson.textinput.uxp", "com.asus.ime",
        "com.google.android.inputmethod.latin", "com.android.inputmethod.latin"
    )
    return pkg in systemPackages ||
        pkg.startsWith("com.android.inputmethod.") ||
        pkg == defaultIme ||
        pkg == defaultDialer
}
