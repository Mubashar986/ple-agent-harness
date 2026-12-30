"""PLE protocol entry point. Official evaluator supplies the model endpoint."""
import taskbridge
from harness import solve
if __name__ == "__main__":
    taskbridge.run(solve)
