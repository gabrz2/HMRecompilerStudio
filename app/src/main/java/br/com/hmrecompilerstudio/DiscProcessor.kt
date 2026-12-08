package br.com.hmrecompilerstudio

import android.content.Context
import android.net.Uri
import com.github.luben.zstd.ZstdInputStream
import java.io.ByteArrayInputStream
import java.io.File
import java.io.RandomAccessFile
import java.security.MessageDigest
import java.util.LinkedHashMap
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class DiscProcessor(private val context: Context) {
    data class Result(
        val discId: String, val title: String, val dolFile: File, val modulesZip: File,
        val moduleCount: Int, val reportFile: File, val report: String
    )

    fun process(uri: Uri, progress: (String) -> Unit): Result {
        val work = File(context.filesDir, "work").apply { mkdirs() }
        val source = File(work, "source-disc.bin")
        progress("Copiando imagem para o armazenamento interno…")
        context.contentResolver.openInputStream(uri)?.use { input ->
            source.outputStream().buffered().use { output ->
                val buffer = ByteArray(1024 * 1024)
                var copied = 0L
                while (true) {
                    val n = input.read(buffer)
                    if (n < 0) break
                    output.write(buffer, 0, n)
                    copied += n
                    if (copied % (16L * 1024 * 1024) < buffer.size)
                        progress("Copiando imagem: ${copied / (1024 * 1024)} MiB")
                }
            }
        } ?: error("O Android não conseguiu abrir o arquivo selecionado.")

        val sha = sha256(source)
        RandomAccessFile(source, "r").use { file ->
            val magic = readAt(file, 0, 4)
            val reader: DiscReader = when {
                magic.contentEquals(byteArrayOf(0x52, 0x56, 0x5A, 1)) -> RvzReader(file)
                magic.contentEquals(byteArrayOf(0x57, 0x49, 0x41, 1)) -> error("WIA ainda não é suportado. Use ISO ou RVZ.")
                else -> IsoReader(file)
            }
            progress("Verificando cabeçalho do disco…")
            val header = reader.read(0, 0x440)
            require(u32(header, 0x1C) == 0xC2339F3DL) { "Magic word de GameCube ausente. O arquivo não parece ser uma ISO/RVZ válida." }
            val discId = String(header, 0, 6, Charsets.US_ASCII)
            val title = String(header, 0x20, 0x40, Charsets.US_ASCII).substringBefore('\u0000').trim()
            val dolOffset = u32(header, 0x420)
            progress("Extraindo executável principal (DOL)…")
            val dh = reader.read(dolOffset, 0x100)
            val sections = mutableListOf<Section>()
            var total = 0x100
            val layouts = listOf(Triple("text", 7, intArrayOf(0x00, 0x48, 0x90)), Triple("data", 11, intArrayOf(0x1C, 0x64, 0xAC)))
            for ((kind, count, offsets) in layouts) for (i in 0 until count) {
                val off = u32(dh, offsets[0] + 4 * i).toInt()
                val addr = u32(dh, offsets[1] + 4 * i)
                val len = u32(dh, offsets[2] + 4 * i).toInt()
                if (len > 0) {
                    require(off >= 0 && len >= 0 && off.toLong() + len <= 128L * 1024 * 1024) { "Seção DOL inválida." }
                    sections += Section(kind, off, addr, len)
                    total = maxOf(total, off + len)
                }
            }
            val bss = u32(dh, 0xD8); val bssSize = u32(dh, 0xDC); val entry = u32(dh, 0xE0)
            require(total <= 128 * 1024 * 1024)
            val dol = reader.read(dolOffset, total)
            val export = File(context.getExternalFilesDir(null), "HMRecompilerStudio/exports").apply { mkdirs() }
            val dolFile = File(export, "main.dol").apply { writeBytes(dol) }
            val stats = analyze(dol, sections, entry)
            progress("Lendo FST e localizando módulos REL…")
            val relDir = File(work, "rel-modules").apply { deleteRecursively(); mkdirs() }
            val rels = extractRels(reader, u32(header, 0x424), u32(header, 0x428), relDir, progress)
            val zip = File(export, "HM-REL-Modules.zip")
            ZipOutputStream(zip.outputStream().buffered()).use { z ->
                relDir.walkTopDown().filter { it.isFile }.forEach { f ->
                    z.putNextEntry(ZipEntry(f.relativeTo(relDir).invariantSeparatorsPath))
                    f.inputStream().buffered().use { it.copyTo(z) }; z.closeEntry()
                }
            }
            val report = buildString {
                appendLine("HM RECOMPILER STUDIO — RELATÓRIO")
                appendLine("Versão: 0.2.1")
                appendLine("Formato: ${if (reader is RvzReader) "RVZ" else "ISO"}")
                appendLine("Game ID: $discId"); appendLine("Título: $title")
                appendLine("SHA-256 da imagem: $sha")
                appendLine("Offset do DOL: 0x${dolOffset.toString(16).uppercase()}")
                appendLine("Tamanho do DOL: ${dol.size} bytes")
                appendLine("Entry point: 0x${entry.toString(16).uppercase()}")
                appendLine("BSS: 0x${bss.toString(16)} + 0x${bssSize.toString(16)}")
                appendLine("FST offset: 0x${u32(header, 0x424).toString(16)}")
                appendLine("FST size: ${u32(header, 0x428)}")
                appendLine("Módulos REL extraídos: ${rels.size}")
                appendLine(); appendLine("MÓDULOS REL"); rels.forEach(::appendLine)
                appendLine(); appendLine("SEÇÕES")
                sections.forEachIndexed { i, s -> appendLine("${s.kind}$i: file=0x${s.offset.toString(16)} addr=0x${s.address.toString(16)} size=0x${s.size.toString(16)}") }
                appendLine(); appendLine("ANÁLISE ESTÁTICA INICIAL")
                appendLine("Bytes de código (text): ${stats.textBytes}")
                appendLine("Instruções PowerPC: ${stats.instructions}")
                appendLine("Candidatos a função (heurística): ${stats.candidates}")
                appendLine("BL: ${stats.bl}"); appendLine("B: ${stats.branch}")
                appendLine("BLR: ${stats.blr}"); appendLine("BCTR: ${stats.bctr}"); appendLine("BCTRL: ${stats.bctrl}")
                appendLine(); appendLine("LIMITAÇÕES")
                appendLine("- Esta versão extrai e inspeciona o DOL; não recompila o jogo.")
                appendLine("- Candidatos a função são heurísticos.")
                appendLine("- Módulos REL são extraídos sem alteração.")
                appendLine("- Runtime ARM64, áudio, GX e pacote R36S ainda não estão implementados.")
            }
            val reportFile = File(export, "HM-Recompiler-Report.txt").apply { writeText(report) }
            return Result(discId, title, dolFile, zip, rels.size, reportFile, report)
        }
    }

    private data class Section(val kind: String, val offset: Int, val address: Long, val size: Int)
    private data class Stats(val textBytes: Long, val instructions: Long, val candidates: Int, val bl: Long, val branch: Long, val blr: Long, val bctr: Long, val bctrl: Long)

    private fun extractRels(r: DiscReader, fstOffset: Long, fstSize: Long, dir: File, progress: (String) -> Unit): List<String> {
        if (fstOffset == 0L || fstSize < 12) return emptyList()
        require(fstSize <= 64L * 1024 * 1024)
        val fst = r.read(fstOffset, fstSize.toInt())
        require((u32(fst, 0) ushr 24) == 1L) { "Entrada raiz FST inválida." }
        val count = u32(fst, 8).toInt()
        require(count in 1..500_000 && count.toLong() * 12 <= fst.size)
        val strings = count * 12
        val dirs = mutableListOf(count to "")
        val found = mutableListOf<String>()
        for (i in 1 until count) {
            while (dirs.size > 1 && i >= dirs.last().first) dirs.removeAt(dirs.lastIndex)
            val p = i * 12; val typeName = u32(fst, p); val isDir = typeName ushr 24 == 1L
            val namePos = strings + (typeName and 0xFFFFFFL).toInt()
            require(namePos in fst.indices)
            var end = namePos
            while (end < fst.size && fst[end].toInt() != 0) end++
            require(end < fst.size)
            val name = String(fst, namePos, end - namePos, Charsets.ISO_8859_1)
            require(name.isNotBlank() && name != "." && name != ".." && !name.contains('/') && !name.contains('\\'))
            val parent = dirs.last().second; val relative = if (parent.isEmpty()) name else "$parent/$name"
            if (isDir) {
                val next = u32(fst, p + 8).toInt()
                require(next in (i + 1)..count); dirs.add(next to relative)
            } else if (name.endsWith(".rel", true)) {
                val off = u32(fst, p + 4); val size = u32(fst, p + 8)
                require(size <= 256L * 1024 * 1024 && off + size <= 8L * 1024 * 1024 * 1024)
                val target = File(dir, relative).canonicalFile
                require(target.path.startsWith(dir.canonicalPath + File.separator))
                target.parentFile?.mkdirs(); target.writeBytes(r.read(off, size.toInt()))
                found.add(relative)
                if (found.size % 8 == 0) progress("Módulos REL extraídos: ${found.size}")
            }
        }
        return found
    }

    private fun analyze(dol: ByteArray, sections: List<Section>, entry: Long): Stats {
        val text = sections.filter { it.kind == "text" }; val data = sections.filter { it.kind == "data" }
        fun inText(a: Long) = text.any { a >= it.address && a < it.address + it.size }
        val starts = hashSetOf(entry); var bl = 0L; var branch = 0L; var blr = 0L; var bctr = 0L; var bctrl = 0L; var ins = 0L
        for (s in text) for (i in 0 until s.size / 4) {
            val w = u32(dol, s.offset + i * 4); val a = s.address + i * 4; val op = (w ushr 26).toInt(); ins++
            if (op == 18) {
                val d = signExtend(w and 0x03FFFFFCL, 26)
                val target = if ((w and 2L) != 0L) d and 0xFFFFFFFFL else (a + d) and 0xFFFFFFFFL
                if ((w and 1L) != 0L) { bl++; if (inText(target)) starts.add(target) } else branch++
            }
            if (w == 0x4E800020L) blr++
            if (w == 0x4E800420L) bctr++
            if (w == 0x4E800421L) bctrl++
            val next = if (i + 1 < s.size / 4) u32(dol, s.offset + (i + 1) * 4) else 0L
            if ((w and 0xFFFF8000L) == 0x94218000L || (w == 0x7C0802A6L && next == 0x90010004L)) starts.add(a)
        }
        for (s in data) {
            var p = (4 - (s.address % 4).toInt()) % 4
            while (p + 4 <= s.size) { val v = u32(dol, s.offset + p); if ((v and 3L) == 0L && inText(v)) starts.add(v); p += 4 }
        }
        return Stats(text.sumOf { it.size.toLong() }, ins, starts.size, bl, branch, blr, bctr, bctrl)
    }

    private fun signExtend(v: Long, bits: Int): Long { val shift = 64 - bits; return (v shl shift) shr shift }
    private fun sha256(file: File): String {
        val d = MessageDigest.getInstance("SHA-256")
        file.inputStream().buffered().use { input -> val b = ByteArray(1024 * 1024); while (true) { val n = input.read(b); if (n < 0) break; d.update(b, 0, n) } }
        return d.digest().joinToString("") { "%02x".format(it) }
    }
    private fun readAt(f: RandomAccessFile, off: Long, size: Int): ByteArray { require(off >= 0 && size >= 0 && off + size <= f.length()); val b = ByteArray(size); f.seek(off); f.readFully(b); return b }
    private fun u32(b: ByteArray, p: Int): Long = ((b[p].toLong() and 255) shl 24) or ((b[p+1].toLong() and 255) shl 16) or ((b[p+2].toLong() and 255) shl 8) or (b[p+3].toLong() and 255)

    private interface DiscReader { fun read(offset: Long, size: Int): ByteArray }
    private class IsoReader(private val f: RandomAccessFile) : DiscReader {
        override fun read(offset: Long, size: Int): ByteArray {
            require(offset >= 0 && size >= 0 && offset + size <= f.length()) { "Leitura fora dos limites da ISO." }
            val b = ByteArray(size); f.seek(offset); f.readFully(b); return b
        }
    }
    private data class Raw(val offset: Long, val size: Long, val groupIndex: Int, val groupCount: Int)
    private data class Group(val dataOffset: Long, val storedFlags: Long, val packed: Int)

    private class RvzReader(private val f: RandomAccessFile) : DiscReader {
        private val compression: Int
        private val chunk: Int
        private val discHeader: ByteArray
        private val isoSize: Long
        private val raw: List<Raw>
        private val groups: List<Group>
        private val cache = object : LinkedHashMap<Int, ByteArray>(9, .75f, true) {
            override fun removeEldestEntry(eldest: MutableMap.MutableEntry<Int, ByteArray>?) = size > 8
        }
        init {
            val h1 = readAt(f, 0, 0x48)
            require(h1.copyOfRange(0, 4).contentEquals(byteArrayOf(0x52, 0x56, 0x5A, 1)))
            val discSize = u32(h1, 0x0C).toInt()
            require(discSize >= 0xD5 && discSize < 16 * 1024 * 1024)
            val h2 = readAt(f, 0x48, discSize)
            require(u32(h2, 0) == 1L) { "RVZ não contém disco GameCube." }
            compression = u32(h2, 4).toInt(); chunk = u32(h2, 0x0C).toInt()
            require(chunk > 0)
            discHeader = h2.copyOfRange(0x10, 0x90); isoSize = u64(h1, 0x24)
            require(isoSize in 0x440L..(8L * 1024 * 1024 * 1024))
            val rc = u32(h2, 0xB4).toInt(); val ro = u64(h2, 0xB8); val rs = u32(h2, 0xC0).toInt()
            val gc = u32(h2, 0xC4).toInt(); val go = u64(h2, 0xC8); val gs = u32(h2, 0xD0).toInt()
            require(rc in 0..2_000_000 && gc in 0..2_000_000)
            val rb = decompress(readAt(f, ro, rs)); require(rb.size >= rc * 24L)
            raw = List(rc) { i -> val p=i*24; Raw(u64(rb,p),u64(rb,p+8),u32(rb,p+16).toInt(),u32(rb,p+20).toInt()) }.sortedBy { it.offset }
            val gb = decompress(readAt(f, go, gs)); require(gb.size >= gc * 12L)
            groups = List(gc) { i -> val p=i*12; Group(u32(gb,p),u32(gb,p+4),u32(gb,p+8).toInt()) }
            raw.forEach { e -> require(e.offset >= 0 && e.size >= 0 && e.offset + e.size <= isoSize && e.groupIndex >= 0 && e.groupCount >= 0 && e.groupIndex.toLong()+e.groupCount <= groups.size.toLong()) }
        }
        override fun read(offset: Long, size: Int): ByteArray {
            require(offset >= 0 && size >= 0 && offset + size <= isoSize) { "Leitura fora dos limites RVZ." }
            val out=ByteArray(size); var written=0; var current=offset
            while(written<size) {
                if(current<0x80) { val n=minOf(size-written,(0x80-current).toInt()); discHeader.copyInto(out,written,current.toInt(),current.toInt()+n); written+=n; current+=n; continue }
                val e=raw.firstOrNull { current>=it.offset && current<it.offset+it.size }
                if(e==null) { val next=raw.firstOrNull { it.offset>current }?.offset ?: isoSize; val n=minOf(size-written,(next-current).coerceAtLeast(1).coerceAtMost(Int.MAX_VALUE.toLong()).toInt()); written+=n; current+=n; continue }
                val skipped=e.offset%BLOCK; val base=e.offset-skipped; val total=e.size+skipped
                val ci=((current-base)/chunk).toInt(); require(ci in 0 until e.groupCount)
                val start=base+ci.toLong()*chunk; val span=minOf(chunk.toLong(),base+total-start).toInt()
                val data=group(e.groupIndex+ci,start,span); val n=minOf(size-written,(start+span-current).toInt()); val from=(current-start).toInt()
                require(from>=0 && from+n<=data.size); data.copyInto(out,written,from,from+n); written+=n; current+=n
            }
            return out
        }
        private fun group(index:Int,discOffset:Long,span:Int):ByteArray {
            synchronized(cache) { cache[index]?.let { return it } }
            require(index in groups.indices); val g=groups[index]
            val compressed=(g.storedFlags and 0x80000000L)!=0L; val stored=g.storedFlags and 0x7FFFFFFFL
            var data=if(stored==0L) ByteArray(span) else { require(stored<=Int.MAX_VALUE); readAt(f,g.dataOffset shl 2,stored.toInt()).let { if(compressed) decompress(it) else it } }
            if(g.packed!=0) data=unpack(data,discOffset,span)
            require(data.size>=span); if(data.size!=span) data=data.copyOf(span)
            synchronized(cache) { cache[index]=data }; return data
        }
        private fun unpack(input:ByteArray,discOffset:Long,total:Int):ByteArray {
            val out=java.io.ByteArrayOutputStream(total); var p=0; var disc=discOffset
            while(out.size()<total) {
                require(p+4<=input.size); var len=u32(input,p).toInt(); p+=4
                val junk=(len and Int.MIN_VALUE)!=0; len=len and Int.MAX_VALUE; require(len>0)
                val count=minOf(len,total-out.size())
                if(junk) { require(p+68<=input.size); val gen=Junk(input.copyOfRange(p,p+68)); p+=68; gen.skip((disc%BLOCK).toInt()); out.write(gen.take(count)) }
                else { require(p+count<=input.size); out.write(input,p,count); p+=len }
                disc+=len
            }
            return out.toByteArray()
        }
        private class Junk(seed:ByteArray) {
            private val state=IntArray(K); private var pos=0; private var view:ByteArray?=null
            init {
                for(i in 0 until 17) state[i]=u32(seed,i*4).toInt()
                for(i in 17 until K) state[i]=(state[i-17] shl 23) xor (state[i-16] ushr 9) xor state[i-1]
                for(i in state.indices) { val x=state[i]; state[i]=(x and 0xFF00FFFF.toInt()) or ((x ushr 2) and 0x00FF0000) }
                repeat(4) { step() }
            }
            private fun step() { for(i in 0 until J) state[i]=state[i] xor state[i+K-J]; for(i in J until K) state[i]=state[i] xor state[i-J]; view=null }
            fun skip(n:Int) { pos+=n; while(pos>=K*4) { step(); pos-=K*4 } }
            fun take(n:Int):ByteArray {
                val out=ByteArray(n); var w=0
                while(w<n) {
                    val bytes=view ?: ByteArray(K*4).also { b -> for(i in state.indices) { val v=state[i]; val q=i*4; b[q]=(v ushr 24).toByte(); b[q+1]=(v ushr 16).toByte(); b[q+2]=(v ushr 8).toByte(); b[q+3]=v.toByte() }; view=b }
                    val count=minOf(n-w,bytes.size-pos); bytes.copyInto(out,w,pos,pos+count); w+=count; pos+=count
                    if(pos==bytes.size) { step(); pos=0 }
                }
                return out
            }
        }
        private fun decompress(b:ByteArray):ByteArray = when(compression) {
            0,1 -> b
            5 -> ZstdInputStream(ByteArrayInputStream(b)).use { it.readBytes() }
            else -> error("Compressão RVZ $compression não suportada; use Zstandard (tipo 5).")
        }
    }
    companion object {
        private const val BLOCK=0x8000L; private const val K=521; private const val J=32
        private fun readAt(f:RandomAccessFile,o:Long,n:Int):ByteArray { require(o>=0 && n>=0 && o+n<=f.length()); val b=ByteArray(n); f.seek(o); f.readFully(b); return b }
        private fun u32(b:ByteArray,p:Int):Long=((b[p].toLong() and 255) shl 24) or ((b[p+1].toLong() and 255) shl 16) or ((b[p+2].toLong() and 255) shl 8) or (b[p+3].toLong() and 255)
        private fun u64(b:ByteArray,p:Int):Long=(u32(b,p) shl 32) or u32(b,p+4)
    }
}
