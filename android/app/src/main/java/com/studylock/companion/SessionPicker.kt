package com.studylock.companion

import android.app.AlertDialog
import android.content.Intent
import android.provider.Settings
import android.view.View
import android.widget.*

internal fun MainActivity.chooseSession(start: () -> Unit) {
    val prefs = focusPrefs()
    if (prefs.getBoolean("monitoring_active", false)) return
    val pad = (18 * resources.displayMetrics.density).toInt()
    fun column() = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
    val body = column().apply { setPadding(pad, 0, pad, pad) }
    fun note(value: String) = TextView(this).apply {
        text = value
        textSize = 14f
        setPadding(0, pad/2, 0, pad/2)
    }
    val modes = RadioGroup(this)
    fun mode(title: String) = RadioButton(this).apply {
        id = View.generateViewId()
        text = title
        modes.addView(this)
    }
    val list = mode("Study list · apps and reading")
    val pin = mode("Pin StudyLock · no other study apps")
    val alert = mode("Alerts only · no app guard")
    body.addView(modes)
    val motion = CheckBox(this).apply {
        text = "Report movement while screen is off"
        isChecked = prefs.getBoolean("motion_enabled", true)
    }
    body.addView(motion)
    body.addView(note("Windows also controls which alerts are enabled. Pin mode follows the PC pickup setting."))
    val choices = column()
    body.addView(choices)
    choices.addView(note("Study list needs the Accessibility app guard. It checks app names and returns Home for unlisted launchable apps. It does not read screen contents. Settings, Home and essential phone controls stay available."))
    choices.addView(Button(this).apply {
        text = if (FocusGuard.connected) "App guard connected" else "Enable StudyLock app guard"
        isAllCaps = false
        setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
    })
    choices.addView(note("Study Reader · exact HTTPS hosts, one address per line. Include each subdomain. Text only. Apps you approve may contain their own browsers."))
    val sites = EditText(this).apply {
        hint = "en.wikipedia.org/wiki/Physics\ndocs.python.org"
        minLines = 2
        setText(prefs.getStringSet("focus_sites", emptySet()).orEmpty().sorted().joinToString("\n"))
    }
    choices.addView(sites)
    val browsers = browserPackages()
    val home = homePackage()
    val apps = packageManager.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0)
        .map { it.activityInfo.packageName to it.loadLabel(packageManager).toString() }
        .distinctBy { it.first }.filter { it.first !in browsers && it.first != packageName &&
            it.first != home && it.first != "com.android.settings" }.sortedBy { it.second.lowercase() }
    val selected = prefs.getStringSet("focus_apps", emptySet()).orEmpty()
        .intersect(apps.map { it.first }.toSet()).toMutableSet()
    val count = note("")
    fun update() { count.text = "Allowed apps · " + selected.size + " selected\nGeneral browsers are excluded." }
    update()
    choices.addView(count)
    val filter = EditText(this).apply { hint = "Search apps"; setSingleLine() }
    choices.addView(filter)
    val boxes = apps.map { (pkg, title) ->
        CheckBox(this).apply {
            text = "$title\n$pkg"
            isChecked = pkg in selected
            setOnCheckedChangeListener { _, checked ->
                if (checked) selected.add(pkg) else selected.remove(pkg)
                update()
            }
            choices.addView(this)
        }
    }
    filter.addTextChangedListener(object : android.text.TextWatcher {
        override fun afterTextChanged(s: android.text.Editable?) {
            boxes.forEach { it.visibility = if (it.text.contains(s.toString(), true)) View.VISIBLE else View.GONE }
        }
        override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
        override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
    })
    modes.setOnCheckedChangeListener { _, id ->
        choices.visibility = if (id == list.id) View.VISIBLE else View.GONE
        motion.visibility = if (id == pin.id) View.GONE else View.VISIBLE
    }
    modes.check(when (prefs.getString("focus_mode", "")) {
        StudyRules.PIN -> pin.id
        StudyRules.ALERT -> alert.id
        else -> list.id
    })
    val dialog = AlertDialog.Builder(this).setTitle("Choose this session")
        .setView(ScrollView(this).apply { addView(body) })
        .setNegativeButton("Cancel", null).setPositiveButton("Start", null).show()
    dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
        val choice = when (modes.checkedRadioButtonId) {
            list.id -> StudyRules.LIST
            pin.id -> StudyRules.PIN
            else -> StudyRules.ALERT
        }
        val edit = prefs.edit()
        if (choice == StudyRules.LIST) {
            if (!FocusGuard.connected) {
                Toast.makeText(this, "Enable StudyLock app guard in Accessibility or choose another mode.", Toast.LENGTH_LONG).show()
                return@setOnClickListener
            }
            val urls = sites.text.lines().map { it.trim() }.filter { it.isNotBlank() }.toSet()
            if (urls.size > 20 || urls.any { it.length > 2048 || StudyRules.bookmark(it) == null }) {
                sites.error = "Use up to 20 HTTPS addresses, one per line"
                sites.requestFocus()
                return@setOnClickListener
            }
            edit.putStringSet("focus_apps", selected.toSet()).putStringSet("focus_sites", urls)
        }
        if (prefs.getBoolean("monitoring_active", false)) return@setOnClickListener
        edit.putString("focus_mode", choice).putBoolean("motion_enabled", motion.isChecked)
            .putInt("interruptions", 0).apply()
        dialog.dismiss()
        start()
    }
}
