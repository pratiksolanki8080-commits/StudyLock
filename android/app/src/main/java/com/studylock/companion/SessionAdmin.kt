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
        // Consent can arrive after the session expired or was cancelled.
        if (!context.guardRequested()) context.releaseAdmin()
    }
}

internal fun guardShouldStayActive(monitoring: Boolean, requested: Boolean, expired: Boolean): Boolean =
    monitoring && requested && !expired

internal fun Context.guardRequested(): Boolean {
    val prefs = focusPrefs()
    return guardShouldStayActive(prefs.getBoolean("monitoring_active", false),
        prefs.getBoolean("request_admin", false),
        prefs.clock().expired(android.os.SystemClock.elapsedRealtime(), bootCounter()))
}

internal fun Context.adminAvailable() = packageManager.hasSystemFeature(PackageManager.FEATURE_DEVICE_ADMIN)

internal fun Context.adminEnabled() = runCatching {
    getSystemService(DevicePolicyManager::class.java)?.isAdminActive(
        ComponentName(this, SessionAdmin::class.java)) == true
}.getOrDefault(false)

internal fun Context.releaseAdmin() {
    // Never let an in-app action release a requested guard before the local timer ends.
    if (guardRequested()) return
    focusPrefs().edit().remove("request_admin").apply()
    if (adminEnabled()) runCatching {
        getSystemService(DevicePolicyManager::class.java)?.removeActiveAdmin(
            ComponentName(this, SessionAdmin::class.java))
    }.onFailure {
        Toast.makeText(this, "Turn off StudyLock in Settings → Device admin apps.", Toast.LENGTH_LONG).show()
    }
}

internal fun MainActivity.askForAdmin(): Boolean {
    if (!guardRequested() || !adminAvailable() || adminEnabled()) return false
    val prompt = Intent(DevicePolicyManager.ACTION_ADD_DEVICE_ADMIN)
        .putExtra(DevicePolicyManager.EXTRA_DEVICE_ADMIN, ComponentName(this, SessionAdmin::class.java))
        .putExtra(DevicePolicyManager.EXTRA_ADD_EXPLANATION,
            "Android requires deactivation before uninstall. StudyLock requests no device policies. StudyLock releases the guard when the session ends. Android Settings can deactivate it for recovery.")
    return runCatching { startActivityForResult(prompt, 71) }.isSuccess
}
