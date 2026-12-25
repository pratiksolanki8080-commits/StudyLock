package com.studylock.companion

import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.net.ConnectivityManager
import android.os.Build
import android.provider.Settings
import android.widget.Toast
import org.json.JSONObject
import java.net.URL
import javax.net.ssl.HttpsURLConnection

internal object FamilyFilter {
    const val PROVIDER = "family.cloudflare-dns.com"
    class Denied : Exception()

    // Only public DNS names. Never forward the URL, query, fragment or pairing address.
    fun check(host: String, lookup: (String, Int) -> String = ::query) {
        if (!host.matches(Regex("[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,63}"))) throw Denied()
        try {
            for (type in listOf(1, 28)) {
                val response = JSONObject(lookup(host, type))
                if (response.getInt("Status") != 0 || response.optBoolean("TC")) throw Denied()
                val answers = response.optJSONArray("Answer") ?: continue
                var found = false
                for (index in 0 until answers.length()) {
                    val answer = answers.getJSONObject(index)
                    if (answer.getInt("type") != type) continue
                    val address = answer.getString("data")
                    if (address.isBlank() || address == "0.0.0.0" ||
                        address.all { it == ':' || it == '0' }) throw Denied()
                    found = true
                }
                if (found) return
            }
        } catch (_: Exception) {
            throw Denied()
        }
        throw Denied()
    }

    private fun query(host: String, type: Int): String {
        val url = URL("https://$PROVIDER/dns-query?name=$host&type=$type")
        val conn = url.openConnection() as HttpsURLConnection
        try {
            conn.connectTimeout = 4000
            conn.readTimeout = 4000
            conn.instanceFollowRedirects = false
            conn.useCaches = false
            conn.setRequestProperty("Accept", "application/dns-json")
            require(conn.responseCode == 200)
            return conn.inputStream.bufferedReader().use { reader ->
                val chunk = CharArray(1024)
                buildString {
                    while (true) {
                        val count = reader.read(chunk)
                        if (count < 0) break
                        require(length + count <= 65536)
                        append(chunk, 0, count)
                    }
                }
            }
        } finally {
            conn.disconnect()
        }
    }
}

internal fun MainActivity.familyDnsSetup() {
    if (Build.VERSION.SDK_INT < 28) return
    val manager = getSystemService(ConnectivityManager::class.java)
    val current = manager?.activeNetwork?.let { manager.getLinkProperties(it)?.privateDnsServerName }
    val provider = FamilyFilter.PROVIDER
    AlertDialog.Builder(this)
        .setTitle("Block adult sites on Android")
        .setMessage("Current network provider: ${current ?: "No custom Private DNS detected"}\n\n" +
            "Cloudflare Families receives DNS lookups and filters known adult and malware domains. Apps using their own DNS may bypass it.\n\n" +
            "1. Note your old setting.\n2. Find Private DNS in Settings.\n3. Choose provider hostname, paste $provider and save.\n\n" +
            "This stays on after studying. Restore your previous setting if internet stops working or to turn it off.")
        .setNegativeButton("Cancel", null)
        .setPositiveButton("Copy & open settings") { _, _ ->
            getSystemService(ClipboardManager::class.java)?.setPrimaryClip(ClipData.newPlainText("Private DNS", provider))
            val actions = listOf("android.settings.PRIVATE_DNS_SETTINGS", Settings.ACTION_WIRELESS_SETTINGS, Settings.ACTION_SETTINGS)
            if (actions.none { runCatching { startActivity(Intent(it)) }.isSuccess }) {
                Toast.makeText(this, "Search Settings for Private DNS", Toast.LENGTH_LONG).show()
            }
        }.show()
}
