package com.studylock.companion

import java.security.MessageDigest
import java.security.SecureRandom
import java.util.Base64
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.PBEKeySpec

internal object SessionPassword {
    const val SAVED = "saved_exit_verifier"
    const val KEY = "exit_verifier"

    private fun derive(password: CharArray, salt: ByteArray): ByteArray {
        val spec = PBEKeySpec(password, salt, 600_000, 256)
        return try {
            SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).encoded
        } finally {
            spec.clearPassword()
        }
    }

    fun create(password: CharArray): String {
        require(password.size in 6..128 && password.any { !it.isWhitespace() })
        val salt = ByteArray(16).also { SecureRandom().nextBytes(it) }
        return Base64.getEncoder().encodeToString(salt + derive(password, salt))
    }

    fun matches(password: CharArray, verifier: String): Boolean {
        if (password.size !in 6..128) return false
        val record = runCatching { Base64.getDecoder().decode(verifier) }.getOrNull() ?: return false
        if (record.size != 48) return false
        return MessageDigest.isEqual(record.copyOfRange(16, 48), derive(password, record.copyOfRange(0, 16)))
    }
}
