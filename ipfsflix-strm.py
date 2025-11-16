
import os
import json
import subprocess

IPFS_GATEWAY = "http://localhost:8080"

def get_ipfs_dir_content(cid):
    links = []
    try:
        ls_result = subprocess.run(['ipfs', 'ls', cid], capture_output=True, text=True, check=True)
        
        for line in ls_result.stdout.strip().split('\n'):
            if not line: continue
            parts = line.split()
            if len(parts) < 3: continue
            
            hash_val = parts[0]
            name = " ".join(parts[2:])

            type_val = 0 # Assume file by default
            try:
                stat_result = subprocess.run(['ipfs', 'object', 'stat', hash_val], capture_output=True, text=True, check=True)
                if "Type: Directory" in stat_result.stdout:
                    type_val = 1
            except subprocess.CalledProcessError:
                pass
            
            links.append({"Name": name, "Hash": hash_val, "Type": type_val})

        return links

    except subprocess.CalledProcessError as e:
        print(f"Error running 'ipfs ls' or 'ipfs object stat' for CID {cid}: {e.stderr}")
        return None
    except FileNotFoundError:
        print("Error: 'ipfs' command not found. Please ensure IPFS is installed and in your PATH.")
        return None

def mirror_ipfs_directory(ipfs_cid, local_path, current_ipfs_path=""):
    print(f"Mirroring IPFS CID: {ipfs_cid} to local path: {local_path}")
    if not os.path.exists(local_path):
        os.makedirs(local_path)

    links = get_ipfs_dir_content(ipfs_cid)
    if not links:
        print(f"No content or links found for CID: {ipfs_cid}")
        return

    for link in links:
        name = link["Name"]
        hash_val = link["Hash"]
        type_val = link["Type"]

        full_ipfs_path = os.path.join(current_ipfs_path, name).replace(os.sep, "/")
        full_local_path = os.path.join(local_path, name)

        if type_val == 0:  # File
            strm_file_path = full_local_path + ".strm"
            ipfs_url = f"{IPFS_GATEWAY}/ipfs/{hash_val}"
            print(f"Creating .strm file: {strm_file_path} pointing to {ipfs_url}")
            with open(strm_file_path, "w") as f:
                f.write(ipfs_url)
        elif type_val == 1:  # Directory
            print(f"Entering directory: {full_local_path}")
            mirror_ipfs_directory(hash_val, full_local_path, full_ipfs_path)

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        print("Usage: python ipfs_mirror.py <IPFS_CID> <LOCAL_OUTPUT_DIRECTORY>")
        sys.exit(1)

    ipfs_cid_to_mirror = sys.argv[1]
    output_directory = sys.argv[2]

    mirror_ipfs_directory(ipfs_cid_to_mirror, output_directory)
    print("Mirroring complete.")

