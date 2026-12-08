package br.com.hmrecompilerstudio

import android.graphics.Typeface
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import java.io.File
import java.util.concurrent.Executors

class MainActivity : ComponentActivity() {
    private val executor = Executors.newSingleThreadExecutor()
    private lateinit var status: TextView
    private lateinit var output: TextView
    private lateinit var progress: ProgressBar
    private lateinit var exportDolButton: Button
    private lateinit var exportReportButton: Button
    private lateinit var exportModulesButton: Button
    private var lastResult: DiscProcessor.Result? = null
    private var pendingExport: File? = null

    private val openDisc = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) processDisc(uri)
    }

    private val createExport = registerForActivityResult(ActivityResultContracts.CreateDocument("*/*")) { uri ->
        val source = pendingExport
        if (uri != null && source != null) {
            runCatching {
                contentResolver.openOutputStream(uri)?.use { out ->
                    source.inputStream().use { input -> input.copyTo(out) }
                } ?: error("Não foi possível abrir o destino.")
            }.onSuccess {
                append("\nArquivo exportado com sucesso.")
            }.onFailure {
                append("\nFalha ao exportar: ${it.message}")
            }
        }
        pendingExport = null
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildUi()
    }

    private fun buildUi() {
        val page = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(18), dp(20), dp(18))
            setBackgroundColor(0xFFF4F1E8.toInt())
        }

        val title = TextView(this).apply {
            text = "HM RECOMPILER STUDIO"
            textSize = 22f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(0xFF283B2D.toInt())
        }
        page.addView(title)

        val subtitle = TextView(this).apply {
            text = "Ferramenta de preparação do port de Harvest Moon: A Wonderful Life para R36S"
            textSize = 14f
            setTextColor(0xFF526052.toInt())
            setPadding(0, dp(6), 0, dp(16))
        }
        page.addView(subtitle)

        val selectButton = Button(this).apply {
            text = "Selecionar ISO / RVZ"
            setOnClickListener { openDisc.launch(arrayOf("*/*")) }
        }
        page.addView(selectButton, matchWrap())

        progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            visibility = View.GONE
            isIndeterminate = true
        }
        page.addView(progress, matchWrap())

        status = TextView(this).apply {
            text = "Aguardando imagem do jogo."
            textSize = 14f
            setTextColor(0xFF283B2D.toInt())
            setPadding(0, dp(12), 0, dp(8))
        }
        page.addView(status)

        val sectionTitle = TextView(this).apply {
            text = "RELATÓRIO DE ANÁLISE"
            textSize = 13f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(0xFF526052.toInt())
            setPadding(0, dp(10), 0, dp(6))
        }
        page.addView(sectionTitle)

        output = TextView(this).apply {
            text = "1. Importe sua cópia do jogo.\n2. O aplicativo identifica ISO/RVZ.\n3. Extrai e verifica o main.dol.\n4. Gera um relatório técnico."
            textSize = 13f
            typeface = Typeface.MONOSPACE
            setTextColor(0xFF202820.toInt())
            setPadding(dp(12), dp(12), dp(12), dp(12))
            setBackgroundColor(0xFFFFFFFF.toInt())
        }
        val scroll = ScrollView(this)
        scroll.addView(output)
        page.addView(scroll, LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f
        ))

        exportDolButton = Button(this).apply {
            text = "Exportar main.dol"
            isEnabled = false
            setOnClickListener { exportFile(lastResult?.dolFile, "main.dol") }
        }
        page.addView(exportDolButton, matchWrap())

        exportReportButton = Button(this).apply {
            text = "Exportar relatório TXT"
            isEnabled = false
            setOnClickListener { exportFile(lastResult?.reportFile, "HM-Recompiler-Report.txt") }
        }
        page.addView(exportReportButton, matchWrap())

        exportModulesButton = Button(this).apply {
            text = "Exportar módulos REL (ZIP)"
            isEnabled = false
            setOnClickListener { exportFile(lastResult?.modulesZip, "HM-REL-Modules.zip") }
        }
        page.addView(exportModulesButton, matchWrap())

        val footer = TextView(this).apply {
            text = "Versão 0.2.1 • Extração de DOL e módulos REL; recompilação ARM64 em desenvolvimento."
            textSize = 11f
            setTextColor(0xFF667066.toInt())
            gravity = Gravity.CENTER
            setPadding(0, dp(12), 0, 0)
        }
        page.addView(footer)

        setContentView(page)
    }

    private fun processDisc(uri: Uri) {
        progress.visibility = View.VISIBLE
        exportDolButton.isEnabled = false
        exportReportButton.isEnabled = false
        exportModulesButton.isEnabled = false
        status.text = "Copiando e analisando a imagem…"
        output.text = "Processamento em andamento. Imagens grandes podem levar alguns minutos."
        executor.execute {
            val result = runCatching {
                DiscProcessor(this).process(uri) { message ->
                    runOnUiThread { status.text = message }
                }
            }
            runOnUiThread {
                progress.visibility = View.GONE
                result.onSuccess {
                    lastResult = it
                    status.text = "Análise concluída: ${it.discId} — ${it.title}"
                    output.text = it.report
                    exportDolButton.isEnabled = true
                    exportReportButton.isEnabled = true
                    exportModulesButton.isEnabled = true
                }.onFailure {
                    status.text = "Não foi possível analisar a imagem."
                    output.text = "ERRO\n${describeFailure(it)}\n\nConfira se o arquivo é uma ISO de GameCube ou um RVZ válido."
                }
            }
        }
    }

    private fun describeFailure(error: Throwable): String {
        return generateSequence(error) { it.cause }
            .take(6)
            .mapIndexed { index, cause ->
                val detail = cause.localizedMessage?.takeIf { it.isNotBlank() }
                "${index + 1}. ${cause.javaClass.name}" + (detail?.let { ": $it" } ?: "")
            }
            .joinToString("\n")
    }

    private fun exportFile(file: File?, suggestedName: String) {
        if (file == null || !file.exists()) return
        pendingExport = file
        createExport.launch(suggestedName)
    }

    private fun append(message: String) {
        output.append(message)
    }

    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()
    private fun matchWrap() = LinearLayout.LayoutParams(
        LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT
    ).apply { bottomMargin = dp(6) }

    override fun onDestroy() {
        executor.shutdown()
        super.onDestroy()
    }
}
