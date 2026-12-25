package com.studylock.companion

import java.net.URI

object StudyRules {
    const val LIST = "list"
    const val PIN = "pin"
    const val ALERT = "alert"

    fun bookmark(raw: String): URI? = runCatching {
        val text = raw.trim()
        val uri = URI(if ("://" in text) text else "https://$text")
        val host = uri.host?.lowercase() ?: return null
        if (!uri.scheme.equals("https", true) || uri.rawUserInfo != null ||
            uri.port !in setOf(-1, 443) || !host.contains('.') ||
            !host.substringAfterLast('.').matches(Regex("[a-z]{2,63}")) ||
            uri.rawAuthority.contains('%') || text.contains('\\')) return null
        uri
    }.getOrNull()

    fun permits(uri: URI, sites: Set<String>): Boolean =
        uri.isAbsolute && bookmark(uri.toString()) != null &&
            sites.any { bookmark(it)?.host?.equals(uri.host, true) == true }

    fun accepted(pkg: String, chosen: Set<String>, essential: Boolean) =
        pkg.isNotBlank() && (essential || pkg in chosen)

    fun redirect(active: Boolean, mode: String?, launchable: Boolean, accepted: Boolean) =
        active && mode == LIST && launchable && !accepted
}
