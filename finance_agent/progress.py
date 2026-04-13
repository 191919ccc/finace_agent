"""
progress.py — 终端进度条 / 动态状态提示模块
在耗时操作（联网搜索、模型分析）期间显示动画，让用户知道程序还在跑
"""
import sys
import time
import threading


class Spinner:
    """
    单行旋转动画 + 阶段状态文字，用法：
        sp = Spinner("正在联网搜索")
        sp.start()
        # ... 耗时操作 ...
        sp.stop("搜索完成")
    """

    FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(self, message: str = "处理中"):
        self.message   = message
        self._stop_evt = threading.Event()
        self._thread   = None
        self._result   = ""

    def _spin(self):
        idx = 0
        while not self._stop_evt.is_set():
            frame = self.FRAMES[idx % len(self.FRAMES)]
            sys.stdout.write(f"\r  {frame}  {self.message}... ")
            sys.stdout.flush()
            time.sleep(0.1)
            idx += 1
        # 打印最终状态
        if self._result:
            sys.stdout.write(f"\r  ✓  {self._result}{' ' * 20}\n")
        else:
            sys.stdout.write(f"\r{' ' * 60}\r")
        sys.stdout.flush()

    def start(self):
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()

    def stop(self, result_msg: str = ""):
        self._result = result_msg
        self._stop_evt.set()
        if self._thread:
            self._thread.join()

    def update(self, message: str):
        """动态修改提示文字（不中断动画）"""
        self.message = message


class ProgressBar:
    """
    多阶段进度条，适合步骤固定的流程：
        pb = ProgressBar(["联网搜索", "模型分析", "生成PDF"])
        pb.next()   # 推进到下一步
        pb.done()   # 全部完成
    """

    def __init__(self, steps: list[str]):
        self.steps   = steps
        self.total   = len(steps)
        self.current = 0
        self._print()

    def _bar_str(self) -> str:
        filled = int(self.current / self.total * 20)
        bar    = "█" * filled + "░" * (20 - filled)
        pct    = int(self.current / self.total * 100)
        step_name = self.steps[self.current - 1] if self.current > 0 else "准备中"
        return f"  [{bar}] {pct:>3}%  {step_name}"

    def _print(self):
        sys.stdout.write(f"\r{self._bar_str()}{' '*10}")
        sys.stdout.flush()

    def next(self):
        self.current = min(self.current + 1, self.total)
        self._print()

    def done(self):
        self.current = self.total
        sys.stdout.write(f"\r  [{'█'*20}] 100%  完成！{' '*20}\n")
        sys.stdout.flush()