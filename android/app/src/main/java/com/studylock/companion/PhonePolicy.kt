package com.studylock.companion

import android.content.Context
import android.content.Intent
import android.provider.Telephony
import android.telecom.TelecomManager

internal object PhonePolicy {
    const val GEMINI = "com.google.android.apps.bard"
    const val GOOGLE = "com.google.android.googlequicksearchbox"
    const val YOUTUBE = "com.google.android.youtube"
    const val INSTAGRAM = "com.instagram.android"

    val essentials = setOf(
        "com.google.android.gm", "com.google.android.apps.messaging", "com.android.mms",
        "com.samsung.android.messaging", "com.google.android.dialer", "com.android.dialer",
        "com.samsung.android.dialer", "com.google.android.calculator", "com.android.calculator2",
        "com.sec.android.app.popupcalculator", "com.miui.calculator", "com.coloros.calculator",
        "com.oneplus.calculator", "com.android.calendar", "com.google.android.calendar",
        "com.samsung.android.calendar", "com.android.deskclock", "com.google.android.deskclock",
        "com.sec.android.app.clockpackage", "com.coloros.alarmclock", "com.oneplus.deskclock"
    )

    fun allows(pkg: String, selected: Set<String>) = pkg in essentials || pkg in selected ||
        (pkg == GOOGLE && GEMINI in selected)

    fun isFeed(url: java.net.URI): Boolean {
        val host = url.host?.lowercase() ?: return false
        val path = url.path?.trimStart('/')?.substringBefore('/')?.lowercase()
        return ((host == "youtube.com" || host.endsWith(".youtube.com")) && path == "shorts") ||
            ((host == "instagram.com" || host.endsWith(".instagram.com")) && path in setOf("reel", "reels"))
    }

    fun markers(pkg: String) = when (pkg) {
        YOUTUBE -> listOf("reel_watch_fragment_root", "reel_progress_bar", "reel_recycler")
        INSTAGRAM -> listOf("clips_viewer_pager", "clips_viewer_view_pager")
        else -> emptyList()
    }
}

internal fun Context.requiredApps(): Set<String> = buildSet {
    addAll(PhonePolicy.essentials)
    runCatching { Telephony.Sms.getDefaultSmsPackage(this@requiredApps) }.getOrNull()?.let { add(it) }
    runCatching { getSystemService(TelecomManager::class.java)?.defaultDialerPackage }.getOrNull()?.let { add(it) }
    for (category in listOf(Intent.CATEGORY_APP_CALCULATOR, Intent.CATEGORY_APP_CALENDAR)) {
        packageManager.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(category), 0)
            .filter { it.activityInfo.applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_SYSTEM != 0 }
            .forEach { add(it.activityInfo.packageName) }
    }
    packageManager.queryIntentActivities(Intent(android.provider.AlarmClock.ACTION_SHOW_ALARMS), 0)
        .filter { it.activityInfo.applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_SYSTEM != 0 }
        .forEach { add(it.activityInfo.packageName) }
}
