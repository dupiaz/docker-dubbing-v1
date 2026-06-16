import json
import subprocess
import os
import sys

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 piper_batch.py <jobs_json_path>")
        sys.exit(1)
        
    jobs_path = sys.argv[1]
    if not os.path.exists(jobs_path):
        print(f"Error: Jobs file not found at {jobs_path}")
        sys.exit(1)
        
    with open(jobs_path, 'r', encoding='utf-8') as f:
        jobs = json.load(f)
        
    print(f"Found {len(jobs)} jobs to process.")
    
    for i, job in enumerate(jobs):
        idx = job['index']
        text = job['text_vi']
        output_file = job['output_file']
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        print(f"[{i+1}/{len(jobs)}] Generating voice for segment {idx}: '{text}'...")
        
        # Pipe input safely to piper CLI to generate the segment
        cmd = ['piper', '--model', '/models/vi_VN-vivos-x_low.onnx', '--output_file', output_file]
        try:
            subprocess.run(cmd, input=text.encode('utf-8'), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print(f"Error generating voice for segment {idx}: {e}")

    print("Batch processing completed successfully!")

if __name__ == "__main__":
    main()
