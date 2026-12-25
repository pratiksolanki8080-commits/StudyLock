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

    // Compare decoded segments. Ignore fragments, repeated slashes and trailing slashes.
    private fun path(uri: URI): List<String>? {
        val decoded = uri.path ?: return null
        if ('\\' in decoded || '%' in decoded || decoded.any { it.isISOControl() }) return null
        val parts = mutableListOf<String>()
        for (part in decoded.split('/')) {
            when (part) {
                "", "." -> Unit
                ".." -> if (parts.isNotEmpty()) parts.removeAt(parts.lastIndex)
                else -> parts.add(part)
            }
        }
        return parts
    }

    private fun query(uri: URI) = uri.rawQuery?.split('&')?.sorted().orEmpty()

    fun permits(uri: URI, sites: Set<String>, blocked: Set<String> = emptySet(),
                pagesOnly: Boolean = false): Boolean {
        if (!uri.isAbsolute || bookmark(uri.toString()) == null) return false
        val target = path(uri) ?: return false
        val allowed = sites.any { entry ->
            val rule = bookmark(entry) ?: return@any false
            rule.host.equals(uri.host, true) &&
                (!pagesOnly || (path(rule) == target && query(rule) == query(uri)))
        }
        if (!allowed) return false
        return blocked.none { entry ->
            val rule = bookmark(entry) ?: return@none false
            val prefix = path(rule) ?: return@none false
            rule.host.equals(uri.host, true) && target.take(prefix.size) == prefix &&
                (rule.rawQuery == null || query(uri).containsAll(query(rule)))
        }
    }

    fun validEntry(value: String): Boolean = value.length <= 2048 &&
        bookmark(value)?.let { path(it) != null } == true

    fun pauseNetwork(pkg: String, own: String, home: String?, essential: Boolean) =
        pkg.isNotBlank() && pkg != own && pkg != home && pkg != "com.android.settings" && !essential

    fun accepted(pkg: String, chosen: Set<String>, essential: Boolean) =
        pkg.isNotBlank() && (essential || PhonePolicy.allows(pkg, chosen))

    fun redirect(active: Boolean, mode: String?, launchable: Boolean, accepted: Boolean) =
        active && mode == LIST && launchable && !accepted
}
