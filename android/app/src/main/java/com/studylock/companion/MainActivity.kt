package com.studylock.companion

import android.Manifest
import android.app.Activity
import android.app.AppOpsManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Process
import android.provider.Settings
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {
    private lateinit var urlInput: EditText
    private lateinit var statusLine: TextView
    private var pendingStart = false
    private var endReceiverRegistered = false
    private val sessionEndedReceiver = object : android.content.BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            runCatching { stopLockTask() }
            if (::statusLine.isInitialized) {
                statusLine.text = "Focus session ended · screen pinning released"
                statusLine.setTextColor(sage)
            }
        }
    }
    private val bg = Color.rgb(10, 16, 13)
    private val cardColor = Color.rgb(18, 29, 23)
    private val textColor = Color.rgb(242, 240, 233)
    private val muted = Color.rgb(161, 173, 163)
    private val sage = Color.rgb(167, 197, 165)
    private val gold = Color.rgb(224, 176, 92)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = bg
        window.navigationBarColor = bg
        val endFilter = android.content.IntentFilter(CompanionService.ACTION_SESSION_ENDED)
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(sessionEndedReceiver, endFilter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            registerReceiver(sessionEndedReceiver, endFilter)
        }
        endReceiverRegistered = true
        handlePairIntent(intent)
        render()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handlePairIntent(intent)
        if (::urlInput.isInitialized) urlInput.setText(intent.data?.getQueryParameter("url") ?: urlInput.text.toString())
    }

    override fun onStart() {
        super.onStart()
        getSharedPreferences("studylock", MODE_PRIVATE).edit().putBoolean("app_visible", true).apply()
        refreshStatus()
    }

    override fun onStop() {
        getSharedPreferences("studylock", MODE_PRIVATE).edit().putBoolean("app_visible", false).apply()
        super.onStop()
    }

    private fun handlePairIntent(source: Intent?) {
        val uri = source?.data ?: return
        if (uri.scheme == "studylock" && uri.host == "pair") {
            val pairedUrl = uri.getQueryParameter("url")
            if (!pairedUrl.isNullOrBlank()) getSharedPreferences("studylock", MODE_PRIVATE).edit().putString("session_url", pairedUrl).apply()
        }
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun rounded(color: Int, radius: Int = 18): GradientDrawable =
        GradientDrawable().apply { setColor(color); cornerRadius = dp(radius).toFloat() }

    private fun label(value: String, size: Float, color: Int, bold: Boolean = false): TextView =
        TextView(this).apply {
            text = value
            textSize = size
            setTextColor(color)
            typeface = if (bold) Typeface.create("sans-serif", Typeface.BOLD) else Typeface.create("sans-serif", Typeface.NORMAL)
        }

    private fun card(parent: LinearLayout, title: String, description: String? = null): LinearLayout {
        val shell = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = rounded(cardColor)
            setPadding(dp(18), dp(17), dp(18), dp(17))
        }
        parent.addView(shell, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { bottomMargin = dp(12) })
        shell.addView(label(title, 15f, textColor, true))
        if (description != null) shell.addView(label(description, 12f, muted).apply { setPadding(0, dp(5), 0, dp(10)) })
        return shell
    }

    private fun actionButton(caption: String, color: Int, onClick: () -> Unit): Button =
        Button(this).apply {
            text = caption
            isAllCaps = false
            textSize = 13f
            setTextColor(if (color == sage) Color.rgb(10, 20, 13) else textColor)
            background = rounded(color, 12)
            setPadding(dp(14), dp(9), dp(14), dp(9))
            setOnClickListener { onClick() }
        }

    private fun render() {
        val scroll = ScrollView(this).apply { setBackgroundColor(bg) }
        val body = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(20), dp(24), dp(20), dp(30)) }
        scroll.addView(body)
        setContentView(scroll)
        body.addView(label("STUDYLOCK  /  ANDROID COMPANION", 10f, gold, true))
        body.addView(label("Keep your promise.", 28f, textColor, true).apply { setPadding(0, dp(8), 0, dp(5)) })
        body.addView(label("A quiet, persistent companion for your PC focus session.", 13f, muted).apply { setPadding(0, 0, 0, dp(18)) })

        val connection = card(body, "Connect to your Windows session", "Scan the QR code on your PC, then tap “Open Android companion” in the browser page. The session token stays in the local Wi-Fi link.")
        urlInput = EditText(this).apply {
            setSingleLine(true); textSize = 12f; setTextColor(textColor); setHintTextColor(muted)
            hint = "http://192.168.x.x:17891/?t=..."
            setPadding(dp(12), dp(12), dp(12), dp(12)); background = rounded(bg, 10)
            setText(getSharedPreferences("studylock", MODE_PRIVATE).getString("session_url", "") ?: "")
        }
        connection.addView(urlInput, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)))
        connection.addView(actionButton("Start phone monitoring", sage) { startMonitoring() }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(50)).apply { topMargin = dp(12) })

        val access = card(body, "Grant the two permissions", "Usage access detects when another app comes to the foreground. The ongoing notification and foreground service keep monitoring alive under Android background limits.")
        access.addView(actionButton("Open Usage Access settings", Color.rgb(39, 58, 44)) {
            startActivity(Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS))
        }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)).apply { topMargin = dp(6) })
        if (Build.VERSION.SDK_INT >= 33) {
            access.addView(actionButton("Allow notifications", Color.rgb(39, 58, 44)) {
                requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 31)
            }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)).apply { topMargin = dp(8) })
        }
        access.addView(actionButton("Pin StudyLock on this screen", Color.rgb(39, 58, 44)) {
            runCatching { startLockTask() }
                .onSuccess { Toast.makeText(this, "Android may ask you to confirm screen pinning.", Toast.LENGTH_LONG).show() }
                .onFailure { Toast.makeText(this, "Screen pinning is unavailable on this device.", Toast.LENGTH_LONG).show() }
        }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)).apply { topMargin = dp(8) })

        val alarm = card(body, "What happens during a focus block", "When you pick up the phone while its screen is off, or switch to another app, StudyLock reports the breach to your PC. The PC timer can pause while Android gives an escalating reminder.")
        listOf(
            "Motion sensing for pickup detection while the screen is off",
            "App-switch monitoring through Android Usage Access",
            "Voice reminders and strong vibration with increasing intensity",
            "A persistent notification while the session is active",
        ).forEach { item -> alarm.addView(label("•  $item", 12f, muted).apply { setPadding(0, dp(5), 0, dp(5)) }) }

        statusLine = label("Not connected yet.", 12f, sage, true)
        statusLine.setPadding(0, dp(8), 0, dp(14))
        body.addView(statusLine)
        body.addView(actionButton("Stop monitoring", Color.rgb(72, 44, 40)) {
            stopService(Intent(this, CompanionService::class.java))
            runCatching { stopLockTask() }
            statusLine.text = "Monitoring stopped."
            statusLine.setTextColor(gold)
        }, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48)))
        body.addView(label("Important: this APK is an accountability alarm, not a device administrator. It cannot prevent the owner from using Android settings, force-stop, uninstall, or bypass the service. Full kiosk enforcement requires device-owner provisioning and is not enabled by an ordinary install.", 10f, gold).apply { setPadding(0, dp(18), 0, 0) })
    }

    private fun hasUsageAccess(): Boolean {
        val appOps = getSystemService(Context.APP_OPS_SERVICE) as AppOpsManager
        return appOps.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), packageName) == AppOpsManager.MODE_ALLOWED
    }

    private fun refreshStatus() {
        if (!::statusLine.isInitialized) return
        val permissions = mutableListOf<String>()
        if (!hasUsageAccess()) permissions.add("Usage Access not granted")
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) permissions.add("notifications not allowed")
        statusLine.text = if (permissions.isEmpty()) "Permissions ready · monitoring can stay active" else permissions.joinToString(" · ")
        statusLine.setTextColor(if (permissions.isEmpty()) sage else gold)
    }

    private fun startMonitoring() {
        val url = urlInput.text.toString().trim()
        val uri = runCatching { Uri.parse(url) }.getOrNull()
        if (uri == null || uri.scheme != "http" || uri.host.isNullOrBlank() || uri.getQueryParameter("t").isNullOrBlank()) {
            Toast.makeText(this, "Scan the desktop QR code first, or paste its full local URL.", Toast.LENGTH_LONG).show()
            return
        }
        getSharedPreferences("studylock", MODE_PRIVATE).edit().putString("session_url", url).apply()
        if (!hasUsageAccess()) {
            Toast.makeText(this, "Grant Usage Access, then return and tap Start again.", Toast.LENGTH_LONG).show()
            startActivity(Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS))
            return
        }
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            pendingStart = true
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 31)
            return
        }
        val service = Intent(this, CompanionService::class.java).putExtra(CompanionService.EXTRA_URL, url)
        if (Build.VERSION.SDK_INT >= 26) startForegroundService(service) else startService(service)
        statusLine.text = "Monitoring active · keep the StudyLock notification visible"
        statusLine.setTextColor(sage)
        Toast.makeText(this, "StudyLock phone monitoring started.", Toast.LENGTH_SHORT).show()
    }

    override fun onDestroy() {
        if (endReceiverRegistered) runCatching { unregisterReceiver(sessionEndedReceiver) }
        super.onDestroy()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 31) {
            refreshStatus()
            if (pendingStart && grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) {
                pendingStart = false
                startMonitoring()
            } else {
                pendingStart = false
                Toast.makeText(this, "Allow notifications to see the active monitoring status.", Toast.LENGTH_LONG).show()
            }
        }
    }
}
