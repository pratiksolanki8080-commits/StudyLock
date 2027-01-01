package com.studylock.companion

import android.app.admin.DeviceAdminReceiver
import android.app.admin.DevicePolicyManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.widget.Toast

/** Only registered through Android's consent UI. No lock, password or wipe policies. */
class SessionAdmin : DeviceAdminReceiver() {
    override fun onEnabled(context: Context, intent: Intent) {
        if (!context.guardRequested()) context.releaseAdmin()
    }

    override fun onDisableRequested(context: Context, intent: Intent): CharSequence {
        if (context.guardRequested()) {
            return "StudyLock uninstall guard stays on until the study timer ends (or you exit with the session password)."
        }
        return "Turn off StudyLock device admin?"
    }

    override fun onDisabled(context: Context, intent: Intent) {
        context.focusPrefs().edit().remove("request_admin").apply()
    }
}

internal fun guardShouldStayActive(monitoring: Boolean, requested: Boolean, expired: Boolean): Boolean =
    monitoring && requested && !expired

internal fun Context.guardRequested(): Boolean {
    val prefs = focusPrefs()
    return guardShouldStayActive(
        prefs.getBoolean("monitoring_active", false),
        prefs.getBoolean("request_admin", false),
        prefs.clock().expired(android.os.SystemClock.elapsedRealtime(), bootCounter()),
    )
}

internal fun Context.adminAvailable() = packageManager.hasSystemFeature(PackageManager.FEATURE_DEVICE_ADMIN)

internal fun Context.adminEnabled() = runCatching {
    getSystemService(DevicePolicyManager::class.java)?.isAdminActive(
        ComponentName(this, SessionAdmin::class.java),
    ) == true
}.getOrDefault(false)

internal fun Context.releaseAdmin() {
    // Never release mid-session while uninstall guard was requested.
    if (guardRequested()) {
        Toast.makeText(
            this,
            "Uninstall guard stays on until the study timer ends (or you exit with password).",
            Toast.LENGTH_LONG,
        ).show()
        return
    }
    focusPrefs().edit().remove("request_admin").apply()
    if (adminEnabled()) runCatching {
        getSystemService(DevicePolicyManager::class.java)?.removeActiveAdmin(
            ComponentName(this, SessionAdmin::class.java),
        )
    }.onFailure {
        Toast.makeText(this, "Turn off StudyLock in Settings \u2192 Device admin apps after the timer.", Toast.LENGTH_LONG).show()
    }
}

internal fun MainActivity.askForAdmin(): Boolean {
    if (!guardRequested() || !adminAvailable() || adminEnabled()) return false
    val prompt = Intent(DevicePolicyManager.ACTION_ADD_DEVICE_ADMIN)
        .putExtra(DevicePolicyManager.EXTRA_DEVICE_ADMIN, ComponentName(this, SessionAdmin::class.java))
        .putExtra(
            DevicePolicyManager.EXTRA_ADD_EXPLANATION,
            getString(R.string.uninstall_guard_explanation),
        )
    return runCatching { startActivityForResult(prompt, 71) }.isSuccess
}
