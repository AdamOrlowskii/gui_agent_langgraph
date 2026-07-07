import argparse
import asyncio
from app.utils.config import Settings
from app.core.agent import GUIAgent

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--goal", required=True)
    p.add_argument("--model", default="qwen2.5vl:3b")
    p.add_argument("--mode", choices=["auto","vision","structural"], default="auto")
    p.add_argument("--max-steps", type=int, default=20)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--trace-path", default="agent_trace.jsonl")
    p.add_argument("--tesseract-cmd", default=None)
    return p.parse_args()

async def amain():
    args = parse_args()
    settings = Settings(
        model=args.model,
        mode=args.mode,
        max_steps=args.max_steps,
        dry_run=args.dry_run,
        trace_path=args.trace_path,
        tesseract_cmd=args.tesseract_cmd,
    )
    agent = GUIAgent(settings)
    result = await agent.run(args.goal)
    print("\\n=== FINAL RESULT ===")
    print(result)

if __name__ == "__main__":
    asyncio.run(amain())
