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

internal fun Context.guardRequested(): Boolean {
    val prefs = focusPrefs()
    return prefs.getBoolean("monitoring_active", false) &&
        prefs.getBoolean("request_admin", false) &&
        !prefs.clock().expired(android.os.SystemClock.elapsedRealtime(), bootCounter())
}

internal fun Context.adminAvailable() = packageManager.hasSystemFeature(PackageManager.FEATURE_DEVICE_ADMIN)

internal fun Context.adminEnabled() = runCatching {
    getSystemService(DevicePolicyManager::class.java)?.isAdminActive(
        ComponentName(this, SessionAdmin::class.java)) == true
}.getOrDefault(false)

internal fun Context.releaseAdmin() {
    AdminConsent.pendingPackage = null
    focusPrefs().edit().remove("request_admin").apply()
    if (adminEnabled()) runCatching {
        getSystemService(DevicePolicyManager::class.java)?.removeActiveAdmin(
            ComponentName(this, SessionAdmin::class.java))
    }.onFailure {
        Toast.makeText(this, "Turn off StudyLock in Settings → Device admin apps.", Toast.LENGTH_LONG).show()
    }
}

internal object AdminConsent { @Volatile var pendingPackage: String? = null }
internal fun MainActivity.askForAdmin(): Boolean {
    if (!guardRequested() || !adminAvailable() || adminEnabled()) return false
    val prompt = Intent(DevicePolicyManager.ACTION_ADD_DEVICE_ADMIN)
        .putExtra(DevicePolicyManager.EXTRA_DEVICE_ADMIN, ComponentName(this, SessionAdmin::class.java))
        .putExtra(DevicePolicyManager.EXTRA_ADD_EXPLANATION,
            "Android requires deactivation before uninstall. StudyLock requests no device policies. Turn off anytime in StudyLock or Settings → Device admin apps.")
    AdminConsent.pendingPackage = prompt.resolveActivity(packageManager)?.packageName
    return runCatching { startActivityForResult(prompt, 71) }.onFailure { AdminConsent.pendingPackage = null }.isSuccess
}
