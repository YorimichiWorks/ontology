// pdf.js の Worker を .js のファイルとして出力する。
// 配布物の .mjs を直接参照すると、nginx が JavaScript の MIME タイプを付けないことがある。
import 'pdfjs-dist/legacy/build/pdf.worker.mjs'
