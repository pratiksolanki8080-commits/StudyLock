package com.studylock.companion

import android.app.AlertDialog
import android.text.InputFilter
import android.text.InputType
import android.view.View
import android.view.WindowManager
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import kotlin.concurrent.thread

/** Each dialog authenticates only the session for which it opened. */
internal fun MainActivity.passwordDialog(existing: String?, changing: Boolean = false, done: (String) -> Unit) {
    val setup = existing == null
    val prefs = focusPrefs()
    val prior = prefs.getString(SessionPassword.SAVED, null)
    val sessionId = prefs.getString("session_id", null)
    val active = !setup && !changing
    val pad = (20 * resources.displayMetrics.density).toInt()
    val body = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(pad, pad / 2, pad, 0)
    }
    body.addView(TextView(this).apply {
        text = if (setup) "Use 6–128 characters. This phone will remember your exit password for future study sessions."
            else if (changing) "Enter the current password before changing it."
            else "Enter this session’s password to stop monitoring and restore app access. Your PC timer may pause."
    })
    fun field(label: String) = EditText(this).apply {
        hint = label
        inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        isSaveEnabled = false
        importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
        filters = arrayOf(InputFilter.LengthFilter(128))
        body.addView(this)
    }
    val first = field(if (setup) "New exit password" else "Current password")
    val again = if (setup) field("Repeat password") else null
    val action = if (changing) (if (setup) "Save" else "Continue") else if (setup) "Start focus" else "End monitoring"
    val dialog = AlertDialog.Builder(this).setTitle(if (changing) "Change exit password" else if (setup) "Set exit password" else "End early?")
        .setView(body).setNegativeButton("Cancel", null).setPositiveButton(action, null).create()
    dialog.window?.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
    dialog.show()
    val button = dialog.getButton(AlertDialog.BUTTON_POSITIVE)
    button.setOnClickListener {
        val value = first.text
        if (value.length < 6 || value.isBlank()) {
            first.error = "Enter at least 6 characters"
            return@setOnClickListener
        }
        if (again != null && !android.text.TextUtils.equals(value, again.text)) {
            again.error = "Passwords differ"
            return@setOnClickListener
        }
        val password = CharArray(value.length) { value[it] }
        button.isEnabled = false
        button.text = "Checking…"
        first.isEnabled = false
        again?.isEnabled = false
        thread(name = "studylock-password") {
            val result = runCatching {
                if (existing == null) SessionPassword.create(password)
                else existing.takeIf { SessionPassword.matches(password, existing) }
            }
            password.fill(' ')
            runOnUiThread {
                if (isFinishing || isDestroyed || !dialog.isShowing) return@runOnUiThread
                val verified = result.getOrNull()
                if (active != prefs.getBoolean("monitoring_active", false) ||
                    prefs.getString(SessionPassword.SAVED, null) != prior ||
                    (active && (prefs.getString("session_id", null) != sessionId ||
                        prefs.getString(SessionPassword.KEY, null) != existing)) ||
                    (changing && !setup && existing != prior)) {
                    dialog.dismiss()
                } else if (verified != null) {
                    dialog.dismiss()
                    if (setup) prefs.edit().putString(SessionPassword.SAVED, verified).apply()
                    done(verified)
                } else {
                    first.isEnabled = true
                    again?.isEnabled = true
                    first.text.clear()
                    first.error = if (result.isFailure) "Password check failed" else "Incorrect password"
                    button.text = action
                    button.isEnabled = true
                }
            }
        }
    }
}


internal fun MainActivity.useExitPassword(done: (String) -> Unit) {
    val prefs = focusPrefs()
    if (prefs.getBoolean("monitoring_active", false)) return
    val saved = prefs.getString(SessionPassword.SAVED, null)
    if (saved == null) passwordDialog(null, done = done) else done(saved)
}
