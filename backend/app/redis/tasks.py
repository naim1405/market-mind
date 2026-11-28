import time


def process_task_func(name: str):
    print(f"🚀 Processing task: {name}")
    time.sleep(10)
    print(f"🚀 DONE task: {name}")
    return {
        "message": f"Task {name} completed successfully",
    }
