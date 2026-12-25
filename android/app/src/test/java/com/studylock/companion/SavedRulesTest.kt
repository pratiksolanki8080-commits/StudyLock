package com.studylock.companion

import android.content.SharedPreferences
import java.lang.reflect.Proxy
import org.junit.Assert.*
import org.junit.Test

class SavedRulesTest {
    @Test fun endingSessionKeepsStudyListsAndSavedPassword() {
        val saved = mutableMapOf<String, Any>(
            "focus_apps" to setOf("org.example.study"),
            "focus_sites" to setOf("example.org"),
            "blocked_pages" to setOf("example.org/feed"),
            SessionPassword.SAVED to "saved",
            SessionPassword.KEY to "active",
            "session_url" to "temporary",
            "monitoring_active" to true
        )
        val editor = Proxy.newProxyInstance(javaClass.classLoader,
            arrayOf(SharedPreferences.Editor::class.java)) { self, call, args ->
            when (call.name) {
                "remove" -> saved.remove(args!![0] as String)
                "putBoolean" -> saved[args!![0] as String] = args[1] as Boolean
                "apply" -> Unit
                else -> error(call.name)
            }
            self
        }
        val prefs = Proxy.newProxyInstance(javaClass.classLoader,
            arrayOf(SharedPreferences::class.java)) { _, call, _ ->
            check(call.name == "edit")
            editor
        } as SharedPreferences
        prefs.endSession()
        assertEquals(setOf("org.example.study"), saved["focus_apps"])
        assertEquals(setOf("example.org"), saved["focus_sites"])
        assertEquals(setOf("example.org/feed"), saved["blocked_pages"])
        assertEquals("saved", saved[SessionPassword.SAVED])
        assertFalse(saved.containsKey(SessionPassword.KEY))
        assertFalse(saved.containsKey("session_url"))
        assertEquals(false, saved["monitoring_active"])
    }
}
