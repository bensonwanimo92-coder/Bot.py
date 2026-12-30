package ai.wanimoo.ask

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

internal object RemoteInference {
    private const val alias = "wanimo_remote_config_v1"
    private const val prefsName = "wanimo_remote_config"
    private const val configKey = "encrypted_config"
    data class Config(val endpoint: String, val token: String)

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(alias, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setRandomizedEncryptionRequired(true).build())
        return generator.generateKey()
    }

    fun save(context: Context, endpoint: String, token: String) {
        val cleanEndpoint = endpoint.trim().trimEnd('/')
        require(cleanEndpoint.startsWith("https://")) { "Use a secure https:// endpoint." }
        require(token.isNotBlank()) { "A user access token is required." }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key())
        val plain = JSONObject().put("endpoint", cleanEndpoint).put("token", token.trim()).toString().toByteArray(Charsets.UTF_8)
        val payload = cipher.iv + cipher.doFinal(plain)
        context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit().putString(configKey, Base64.encodeToString(payload, Base64.NO_WRAP)).apply()
    }

    fun load(context: Context): Config? = runCatching {
        val encoded = context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).getString(configKey, null) ?: return null
        val payload = Base64.decode(encoded, Base64.NO_WRAP)
        require(payload.size > 12)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, payload.copyOfRange(0, 12)))
        val json = JSONObject(String(cipher.doFinal(payload.copyOfRange(12, payload.size)), Charsets.UTF_8))
        Config(json.getString("endpoint"), json.getString("token"))
    }.getOrNull()

    fun clear(context: Context) { context.getSharedPreferences(prefsName, Context.MODE_PRIVATE).edit().remove(configKey).apply() }

    fun ask(context: Context, prompt: String): String? {
        val config = load(context) ?: return null
        val connection = URL(config.endpoint + "/v1/chat/completions").openConnection() as HttpURLConnection
        connection.requestMethod = "POST"
        connection.connectTimeout = 15000
        connection.readTimeout = 120000
        connection.doOutput = true
        connection.setRequestProperty("Authorization", "Bearer " + config.token)
        connection.setRequestProperty("Content-Type", "application/json")
        connection.setRequestProperty("Accept", "application/json")
        val body = JSONObject().put("model", "wanimo").put("messages", JSONArray().put(JSONObject().put("role", "user").put("content", prompt))).put("temperature", 0.2).put("max_tokens", 1200).toString()
        return try {
            connection.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            val status = connection.responseCode
            val stream = if (status in 200..299) connection.inputStream else connection.errorStream
            val response = stream?.bufferedReader()?.use { it.readText() }.orEmpty()
            if (status !in 200..299) "Wanimo online request failed (HTTP " + status + "): " + response.take(300)
            else JSONObject(response).getJSONArray("choices").getJSONObject(0).getJSONObject("message").optString("content").trim().ifBlank { "Online model returned an empty response." }
        } catch (e: Exception) { "Wanimo online connection failed: " + (e.message ?: e.javaClass.simpleName) }
        finally { connection.disconnect() }
    }
}
