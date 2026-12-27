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
    val required = requiredApps()
    val browsers = browserPackages() - required - PhonePolicy.GEMINI
    val home = homePackage()
    val apps = packageManager.queryIntentActivities(
        Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0
    ).map { AppRow(it.activityInfo.packageName, it.loadLabel(packageManager).toString()) }
        .distinctBy { it.pkg }
        .filter { it.pkg !in browsers && it.pkg != packageName && it.pkg != home && it.pkg != "com.android.settings" }
        .sortedWith(compareBy<AppRow> { it.pkg !in required }.thenBy { it.pkg !in chosen }.thenBy { it.label.lowercase() })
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
    fun update() {
        count.text = "${selected.size} allowed  •  ${selected.count { it in required }} essentials" +
            if (PhonePolicy.GEMINI in selected) "\nGemini also allows the Google app, including Search." else ""
    }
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
                val fixed = app.pkg in required
                val host = app.pkg == PhonePolicy.GOOGLE && PhonePolicy.GEMINI in selected
                if (fixed) text = app.label + "  ·  Always on"
                if (host) text = "Google  ·  Used by Gemini"
                isEnabled = !fixed && !host
                isChecked = fixed || host || app.pkg in selected
                val icon = runCatching { packageManager.getApplicationIcon(app.pkg) }.getOrNull()
                icon?.setBounds(0, 0, pad * 2, pad * 2)
                compoundDrawablePadding = pad / 2
                setCompoundDrawablesRelative(null, null, icon, null)
                setOnCheckedChangeListener { _, checked ->
                    if (checked) selected.add(app.pkg) else selected.remove(app.pkg)
                    update()
                    if (app.pkg == PhonePolicy.GEMINI) notifyDataSetChanged()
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

internal fun MainActivity.chooseSession(suggestion: OfflineClock?, phoneOnly: Boolean = false, start: (String?) -> Unit) {
    val prefs = focusPrefs()
    if (prefs.getBoolean("monitoring_active", false)) return
    val pad = (18 * resources.displayMetrics.density).toInt()
    val body = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(pad, 0, pad, pad) }
    val accent = android.graphics.Color.rgb(178, 218, 171)
    fun section(title: String) = TextView(this).apply {
        text = title
        setTextColor(accent)
        textSize = 15f
        setTypeface(typeface, android.graphics.Typeface.BOLD)
        setPadding(0, pad, 0, pad / 3)
        body.addView(this)
    }
    fun note(value: String) = TextView(this).apply {
        text = value
        textSize = 13f
        setTextColor(android.graphics.Color.rgb(194, 204, 195))
        setPadding(0, pad / 2, 0, pad / 2)
        body.addView(this)
    }
    fun option(value: String, enabled: Boolean) = Switch(this).apply {
        minHeight = pad * 3
        switchPadding = pad / 2
        text = value
        isChecked = enabled
        body.addView(this)
    }
    fun button(title: String) = Button(this).apply {
        text = title
        isAllCaps = false
        background = android.graphics.drawable.GradientDrawable().apply {
            cornerRadius = pad * 0.7f
            setColor(android.graphics.Color.rgb(45, 70, 53))
        }
        setTextColor(accent)
        body.addView(this, LinearLayout.LayoutParams(-1, -2).apply { topMargin = pad / 3 })
    }
    fun addresses(key: String, example: String) = EditText(this).apply {
        hint = example
        maxLines = 4
        setText(prefs.getStringSet(key, emptySet()).orEmpty().sorted().joinToString("\n"))
        body.addView(this)
    }
    val required = requiredApps()
    val installed = packageManager.queryIntentActivities(
        Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0
    ).map { it.activityInfo.packageName }.toSet()
    var apps = ((prefs.getStringSet("focus_apps", emptySet()).orEmpty() -
        (browserPackages() - PhonePolicy.GEMINI)) + required).intersect(installed)
    val guard = option("Uninstall guard · this session", false)
    guard.isEnabled = adminAvailable()
    note(if (guard.isEnabled)
        "Optional Device Admin access for Study list or Pin. No wipe or screen lock permissions."
        else "Device Admin is unavailable on this phone.")
    if (prefs.contains(SessionPassword.SAVED)) {
        button("Change saved exit password").setOnClickListener {
            val current = prefs.getString(SessionPassword.SAVED, null) ?: return@setOnClickListener
            passwordDialog(current, changing = true) {
                passwordDialog(null, changing = true) {
                    Toast.makeText(this, "Exit password updated", Toast.LENGTH_SHORT).show()
                }
            }
        }
    }
    var minutes = prefs.getInt("offline_minutes", 60)
    if (suggestion != null && !suggestion.flow) {
        val seconds = (suggestion.deadline + 999) / 1000
        section("Phone timer · ${seconds / 60} min ${seconds % 60} sec")
    } else {
        val backup = button("Phone timer  ·  $minutes min")
        backup.setOnClickListener {
            val durations = listOf(5, 10, 15, 25, 30, 45, 60, 90, 120, 180, 240)
            AlertDialog.Builder(this).setTitle("Choose phone duration")
                .setItems(durations.map { "$it minutes" }.toTypedArray()) { _, index ->
                    minutes = durations[index]
                    backup.text = "Phone timer  ·  $minutes min"
                }.setNegativeButton("Cancel", null).show()
        }
    }
    note("This timer starts on your phone. Closing or ending Windows study cannot unlock it. Use your password to finish Study list or Pin early.")
    val motion = option("Alert on screen-off movement", false)
    val voice = if (phoneOnly) option("Voice reminders", prefs.getBoolean("local_voice", true)) else null
    val vibrate = if (phoneOnly) option("Vibration reminders", prefs.getBoolean("local_vibrate", true)) else null
    if (phoneOnly) note("App-switch reminders use Usage Access. Study list blocking uses the Accessibility app guard.")
    val pin = button("▣   Pin StudyLock instead")
    note("Pin keeps one screen open. Choose Study list below to use multiple apps.")
    section("01   Your study apps")
    note("Always on where installed · Phone, Messages, Gmail, Calculator, Calendar and Clock.")
    val picker = button("＋   Allowed apps  ·  ${apps.size}")
    val host = note("Gemini also allows the Google app, including Search.")
    fun showHost() { host.visibility = if (PhonePolicy.GEMINI in apps) View.VISIBLE else View.GONE }
    showHost()
    picker.setOnClickListener {
        pickApps(apps) {
            apps = it + required.intersect(installed)
            picker.text = "＋   Allowed apps  ·  ${apps.size}"
            showHost()
        }
    }
    if (!FocusGuard.connected) {
        note("App guard checks app names and sends unlisted apps Home. Enable it in Accessibility.")
        button("Enable app guard").setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
    }
    section("02   Distraction filters")
    val feeds = option("Block Reels & Shorts", prefs.getBoolean("block_feeds", false))
    val feedInfo = note("Also blocks direct feed links in Reader. The optional Shorts and Reels service uses screen access to check player IDs in YouTube and Instagram locally. No text or images are saved.")
    val enableFeeds = button("Enable Shorts and Reels service")
    enableFeeds.setOnClickListener { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }
    fun feedState() {
        feedInfo.visibility = if (feeds.isChecked) View.VISIBLE else View.GONE
        enableFeeds.visibility = if (feeds.isChecked && !FeedGuard.connected) View.VISIBLE else View.GONE
    }
    feeds.setOnCheckedChangeListener { _, _ -> feedState() }
    feedState()
    val family = option("Block adult sites in Reader", prefs.getBoolean("family_filter", false))
    note("One tap. Cloudflare Families checks domains only. Unverified sites stay closed.")
    section("03   Study Reader")
    val expand = button("Website rules   ▾")
    val webStart = body.childCount
    note("Allowed sites · one per line. Only listed sites open in Reader. Live pages need internet. Other apps can have their own browsers.")
    val sites = addresses("focus_sites", "archive.org")
    val exact = option("Only these exact pages", prefs.getBoolean("exact_pages", false))
    note("Blocked pages and their subpages")
    val denied = addresses("blocked_pages", "archive.org/details/example")
    val webEnd = body.childCount
    fun web(open: Boolean) {
        for (i in webStart until webEnd) body.getChildAt(i).visibility = if (open) View.VISIBLE else View.GONE
        expand.text = if (open) "Hide website rules   ▴" else "Website rules  ·  ${sites.text.lines().count { it.isNotBlank() }} sites   ▾"
    }
    web(phoneOnly)
    expand.setOnClickListener { web(!sites.isShown) }
    val offline = option("Pause internet for unlisted apps", false)
    val strict = option("Also pause selected study apps", false)
    strict.visibility = View.GONE
    offline.setOnCheckedChangeListener { _, on ->
        strict.visibility = if (on) View.VISIBLE else View.GONE
        if (!on) strict.isChecked = false
    }
    note("Local VPN. Essentials stay online. The extra pause stops Gemini and other selected apps from connecting.")
    val dialog = AlertDialog.Builder(this).setTitle("Study list")
        .setView(ScrollView(this).apply { addView(body) })
        .setNeutralButton("Alerts only", null)
        .setNegativeButton("Cancel", null).setPositiveButton("Next", null).show()
    dialog.window?.setBackgroundDrawable(android.graphics.drawable.GradientDrawable().apply {
        setColor(android.graphics.Color.rgb(16, 28, 21))
        cornerRadius = pad.toFloat()
    })
    dialog.window?.decorView?.viewTreeObserver?.addOnWindowFocusChangeListener { focused ->
        if (focused) feedState()
    }
    // Keep the switch off until explicitly confirmed, including after Back or an outside tap.
    var guardConfirmed = false
    guard.setOnCheckedChangeListener { _, checked ->
        if (!checked) {
            guardConfirmed = false
        } else if (!guardConfirmed) {
            guard.isChecked = false
            AlertDialog.Builder(this)
                .setTitle(R.string.uninstall_guard_title)
                .setMessage(R.string.uninstall_guard_warning)
                .setNegativeButton(R.string.uninstall_guard_cancel, null)
                .setPositiveButton(R.string.uninstall_guard_use) { _, _ ->
                    if (dialog.isShowing && !isFinishing && !isDestroyed) {
                        guardConfirmed = true
                        guard.isChecked = true
                    }
                }.show()
        }
    }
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
            .putBoolean("block_feeds", feeds.isChecked)
            .putBoolean("pause_selected", strict.isChecked)
            .putStringSet("session_essentials", required.intersect(installed))
        voice?.let { edit.putBoolean("local_voice", it.isChecked) }
        vibrate?.let { edit.putBoolean("local_vibrate", it.isChecked) }
        edit.putBoolean("request_admin", guardConfirmed && guard.isChecked && mode != StudyRules.ALERT)
        edit.putInt("offline_minutes", minutes).putString("focus_mode", mode).putBoolean("motion_enabled", motion.isChecked)
            .putBoolean("reader_only", rules != null && offline.isChecked)
            .putInt("interruptions", 0).apply()
        dialog.dismiss()
        start(key)
    }
    dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener {
        AlertDialog.Builder(this).setTitle("Alerts only?")
            .setMessage("No app blocking or password. Use Study list for blocking.")
            .setPositiveButton("Start") { _, _ -> launch(StudyRules.ALERT, null) }
            .setNegativeButton("Back", null).show()
    }
    pin.setOnClickListener {
        AlertDialog.Builder(this).setTitle("Pin this screen?")
            .setMessage("You cannot switch to allowed apps while pinned. Your saved password will be used for early exit. Set one if prompted, then confirm Android’s pin prompt. Android still controls unpinning.")
            .setPositiveButton("Continue") { _, _ ->
                useExitPassword { launch(StudyRules.PIN, it) }
            }.setNegativeButton("Back", null).show()
    }
    fun entries(field: EditText): Set<String>? {
        val values = field.text.lines().map { it.trim() }.filter { it.isNotBlank() }.toSet()
        if (values.size <= 20 && values.all(StudyRules::validEntry)) return values
        web(true)
        field.error = "Use up to 20 valid HTTPS addresses, one per line"
        field.requestFocus()
        return null
    }
    dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
        if (!FocusGuard.connected) {
            Toast.makeText(this, "Enable StudyLock in Accessibility first.", Toast.LENGTH_LONG).show()
            return@setOnClickListener
        }
        if (feeds.isChecked && !FeedGuard.connected) {
            feedState()
            Toast.makeText(this, "Enable StudyLock · Shorts and Reels in Accessibility or turn the filter off.", Toast.LENGTH_LONG).show()
            return@setOnClickListener
        }
        val allow = entries(sites) ?: return@setOnClickListener
        val block = entries(denied) ?: return@setOnClickListener
        if (allow.any { !StudyRules.permits(StudyRules.bookmark(it)!!, allow, block, exact.isChecked) }) {
            web(true)
            sites.error = "An allowed address is also blocked. Choose a different starting page."
            sites.requestFocus()
            return@setOnClickListener
        }
        val next = {
            if (dialog.isShowing) useExitPassword { launch(StudyRules.LIST, it, allow to block) }
        }
        if (offline.isChecked) requestReaderNetwork(next) else next()
    }
}
