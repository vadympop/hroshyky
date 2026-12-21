import asyncio
import signal


def stop_on_signal() -> asyncio.Event:
    """An event that is set when the process is asked to stop, by Docker or by Ctrl+C."""
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signal_number in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(signal_number, stop.set)
        except NotImplementedError:
            # Windows. Ctrl+C still works there: asyncio.run() cancels the main task.
            break
    return stop
