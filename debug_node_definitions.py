import requests
import json

# Get node definitions from the API
url = "http://127.0.0.1:8188/object_info"
response = requests.get(url)
node_info = response.json()

# Check specific nodes
nodes_to_check = ["KSampler", "CheckpointLoaderSimple", "CLIPTextEncode", "VAEDecode", "EmptyLatentImage"]

for node_name in nodes_to_check:
    if node_name in node_info:
        info = node_info[node_name]
        print(f"\n=== {node_name} ===")
        
        # Print inputs
        print("\nInputs:")
        if "input" in info and "required" in info["input"]:
            for inp_name, inp_info in info["input"]["required"].items():
                print(f"  {inp_name}: {inp_info}")
        
        if "input" in info and "optional" in info["input"]:
            print("\nOptional inputs:")
            for inp_name, inp_info in info["input"]["optional"].items():
                print(f"  {inp_name}: {inp_info}")
        
        # Print outputs
        print("\nOutputs:")
        if "output" in info:
            for i, out in enumerate(info["output"]):
                print(f"  {i}: {out}")
        
        # Print output node flag
        if "output_node" in info:
            print(f"\nIs output node: {info['output_node']}")