package com.studylock.companion

import android.app.AlertDialog
import android.content.Intent
import android.provider.Settings
import android.text.Editable
import android.text.TextWatcher
import android.view.View
import android.view.ViewGroup
import android.widget.*

private data class AppRow(val pkg: String, val label: String)

private fun MainActivity.pickApps(chosen: Set<String>, save: (Set<String>) -> Unit) {
    val browsers = browserPackages()
    val home = homePackage()
    val apps = packageManager.queryIntentActivities(
        Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0
    ).map { AppRow(it.activityInfo.packageName, it.loadLabel(packageManager).toString()) }
        .distinctBy { it.pkg }
        .filter { it.pkg !in browsers && it.pkg != packageName && it.pkg != home && it.pkg != "com.android.settings" }
        .sortedWith(compareBy<AppRow> { it.pkg !in chosen }.thenBy { it.label.lowercase() })
    val duplicates = apps.groupingBy { it.label }.eachCount()
    val selected = chosen.intersect(apps.map { it.pkg }.toSet()).toMutableSet()
    val body = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
    val search = EditText(this).apply { hint = "Find an app"; setSingleLine() }
    val count = TextView(this)
    val pad = (16 * resources.displayMetrics.density).toInt()
    body.setPadding(pad, 0, pad, 0)
    body.addView(search)
    body.addView(count)
    val list = ListView(this)
    body.addView(list, LinearLayout.LayoutParams(-1, 0, 1f))
    val height = (resources.displayMetrics.heightPixels * 0.56).toInt()
    val frame = FrameLayout(this).apply { addView(body, FrameLayout.LayoutParams(-1, height)) }
    fun update() { count.text = "${selected.size} allowed · browsers stay blocked" }
    update()
    var shown = apps
    val adapter = object : BaseAdapter() {
        override fun getCount() = shown.size
        override fun getItem(position: Int) = shown[position]
        override fun getItemId(position: Int) = position.toLong()
        override fun getView(position: Int, old: View?, parent: ViewGroup): View {
            val app = getItem(position)
            return (old as? CheckBox ?: CheckBox(this@pickApps)).apply {
                setOnCheckedChangeListener(null)
                minHeight = pad * 3
                text = if (duplicates[app.label] == 1) app.label else app.label + "\n" + app.pkg
                isChecked = app.pkg in selected
                setOnCheckedChangeListener { _, checked ->
                    if (checked) selected.add(app.pkg) else selected.remove(app.pkg)
                    update()
                }
            }
        }
    }
    list.adapter = adapter
    search.addTextChangedListener(object : TextWatcher {
        override fun afterTextChanged(s: Editable?) {
            val term = s.toString().trim()
            shown = apps.filter { it.label.contains(term, true) || it.pkg.contains(term, true) }
            adapter.notifyDataSetChanged()
            list.setSelection(0)
        }
        override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
        override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
    })
    AlertDialog.Builder(this).setTitle("Allowed apps").setView(frame)
        .setNegativeButton("Cancel", null).setPositiveButton("Done") { _, _ -> save(selected.toSet()) }.show()
}

internal fun MainActivity.chooseSession(start: (String?) -> Unit) {
    val prefs = focusPrefs()
    if (prefs.getBoolean("monitoring_active", false)) return
    val pad = (18 * resources.displayMetrics.density).toInt()
    val body = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(pad, 0, pad, pad) }
    fun note(value: String) = TextView(this).apply {
        text = value
        textSize = 14f
        setPadding(0, pad / 2, 0, pad / 2)
        body.addView(this)
    }
    fun option(value: String, enabled: Boolean) = CheckBox(this).apply {
        text = value
        isChecked = enabled
        body.addView(this)
    }
    fun button(title: String) = Button(this).apply {
        text = title
        isAllCaps = false
        body.addView(this)
    }
    fun addresses(key: String, example: String) = EditText(this).apply {
        hint = example
        maxLines = 4
        setText(prefs.getStringSet(key, emptySet()).orEmpty().sorted().joinToString("\n"))
        body.addView(this)
    }
    var apps = prefs.getStringSet("focus_apps", emptySet()).orEmpty().toSet() - browserPackages()
    note("Only selected apps can open. Home, Settings and essential phone controls remain available.")
    val picker = button("Allowed apps · ${apps.size}")
    picker.setOnClickListener {
        pickApps(apps) {
            apps = it
            picker.text = "Allowed apps · ${it.size}"
        }
    }
    note("Allowed websites · one HTTPS address per line. Leave empty to block all reading.")
    val sites = addresses("focus_sites", "archive.org")
    val exact = option("Allow only the exact pages above", prefs.getBoolean("exact_pages", false))
    note("Blocked pages · also blocks paths beneath each page")
    val denied = addresses("blocked_pages", "archive.org/details/example")
    val family = option("Block adult sites in Study Reader", prefs.getBoolean("family_filter", false))
    note("Checks approved domains with Cloudflare Families. Adult, malware and unverified sites stay closed. Page paths are not sent.")
    val offline = option("Only Study Reader online", false)
    note("Optional local VPN pauses internet for ordinary launchable apps, even allowed apps. No traffic is recorded or forwarded. Without it, approved apps can browse internally.")
    val motion = option("Alert on screen-off movement", prefs.getBoolean("motion_enabled", false))
    if (!FocusGuard.connected) {
        note("Enable StudyLock in Accessibility. It checks app names and returns unlisted apps Home without reading the screen.")
        button("Enable app guard").setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
    }
    val dialog = AlertDialog.Builder(this).setTitle("Study list")
        .setView(ScrollView(this).apply { addView(body) })
        .setNeutralButton("Other modes", null)
        .setNegativeButton("Cancel", null).setPositiveButton("Next", null).show()
    fun launch(mode: String, key: String?, rules: Pair<Set<String>, Set<String>>? = null) {
        if (isDestroyed || isFinishing || prefs.getBoolean("monitoring_active", false)) return
        if (rules != null && !FocusGuard.connected) {
            Toast.makeText(this, "Enable the app guard and try again.", Toast.LENGTH_LONG).show()
            return
        }
        val edit = prefs.edit()
        if (rules != null) edit.putStringSet("focus_apps", apps)
            .putStringSet("focus_sites", rules.first).putStringSet("blocked_pages", rules.second)
            .putBoolean("exact_pages", exact.isChecked)
            .putBoolean("family_filter", family.isChecked)
        edit.putString("focus_mode", mode).putBoolean("motion_enabled", motion.isChecked)
            .putBoolean("reader_only", rules != null && offline.isChecked)
            .putInt("interruptions", 0).apply()
        dialog.dismiss()
        start(key)
    }
    dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener {
        AlertDialog.Builder(this).setTitle("Other modes · no password")
            .setItems(arrayOf("Pin StudyLock", "Alerts only")) { _, i ->
                launch(if (i == 0) StudyRules.PIN else StudyRules.ALERT, null)
            }.setNegativeButton("Back", null).show()
    }
    fun entries(field: EditText): Set<String>? {
        val values = field.text.lines().map { it.trim() }.filter { it.isNotBlank() }.toSet()
        if (values.size <= 20 && values.all(StudyRules::validEntry)) return values
        field.error = "Use up to 20 valid HTTPS addresses, one per line"
        field.requestFocus()
        return null
    }
    dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
        if (!FocusGuard.connected) {
            Toast.makeText(this, "Enable StudyLock in Accessibility first.", Toast.LENGTH_LONG).show()
            return@setOnClickListener
        }
        val allow = entries(sites) ?: return@setOnClickListener
        val block = entries(denied) ?: return@setOnClickListener
        if (allow.any { !StudyRules.permits(StudyRules.bookmark(it)!!, allow, block, exact.isChecked) }) {
            sites.error = "An allowed address is also blocked. Choose a different starting page."
            sites.requestFocus()
            return@setOnClickListener
        }
        val next = {
            if (dialog.isShowing) passwordDialog(null) { launch(StudyRules.LIST, it, allow to block) }
        }
        if (offline.isChecked) requestReaderNetwork(next) else next()
    }
}
