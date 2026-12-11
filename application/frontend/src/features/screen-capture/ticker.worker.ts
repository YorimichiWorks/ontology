// 受け取った間隔(ミリ秒)ごとに、メインスレッドへ合図を送る。
// Worker のタイマーは、タブが背後に回っても間引かれにくい。
self.onmessage = (event: MessageEvent<number>) => {
  setInterval(() => self.postMessage(null), event.data)
}
