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
internal fun MainActivity.passwordDialog(existing: String?, done: (String) -> Unit) {
    val setup = existing == null
    val pad = (20 * resources.displayMetrics.density).toInt()
    val body = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(pad, pad / 2, pad, 0)
    }
    body.addView(TextView(this).apply {
        text = if (setup) "Use 6–128 characters. You can ask a study partner to set it. Only needed to stop early. If the PC disconnects, the phone timer continues."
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
    val first = field("Session password")
    val again = if (setup) field("Repeat password") else null
    val action = if (setup) "Start focus" else "End monitoring"
    val dialog = AlertDialog.Builder(this).setTitle(if (setup) "Set exit password" else "End early?")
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
                val prefs = focusPrefs()
                if (setup == prefs.getBoolean("monitoring_active", false) ||
                    (!setup && prefs.getString(SessionPassword.KEY, null) != existing)) {
                    dialog.dismiss()
                } else if (verified != null) {
                    dialog.dismiss()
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
