
import subprocess
import argparse
import logging
from pathlib import Path
from typing import List, Dict, Optional

IPFS_GATEWAY = "http://localhost:8080"

def get_ipfs_dir_content(cid: str) -> List[Dict[str, int | str]]:
    """
    Retrieve the list of links (files and sub‑directories) for a given IPFS CID.

    Returns a list of dictionaries with keys:
        - ``Name``: entry name
        - ``Hash``: the CID of the entry
        - ``Type``: ``0`` for file, ``1`` for directory (mirroring the original logic)
    """
    links: List[Dict[str, int | str]] = []
    try:
        ls_result = subprocess.run(
            ["ipfs", "ls", cid],
            capture_output=True,
            text=True,
            check=True,
        )
        for line in ls_result.stdout.strip().split("\n"):
            if not line:
                continue
            parts = line.split()
            if len(parts) < 3:
                continue

            hash_val = parts[0]
            size = parts[1]
            name = " ".join(parts[2:])

            type_val = 1 if size == "-" else 0  # Directory if size column is '-'

            links.append({"Name": name, "Hash": hash_val, "Type": type_val})

        return links

    except subprocess.CalledProcessError as e:
        logging.error(
            "Error running 'ipfs ls' or 'ipfs object stat' for CID %s: %s",
            cid,
            e.stderr,
        )
        return []
    except FileNotFoundError:
        logging.error(
            "Error: 'ipfs' command not found. Please ensure IPFS is installed and in your PATH."
        )
        return []

def mirror_ipfs_directory(
    ipfs_cid: str,
    local_path: Path,
    overwrite: bool = False,
    recurse: bool = True,
    current_ipfs_path: str = "",
    gateway: str = IPFS_GATEWAY,
) -> None:
    """
    Recursively mirror an IPFS directory to the local filesystem.

    For each file a ``.strm`` file is created containing the HTTP gateway URL.
    Existing ``.strm`` files are left untouched unless ``overwrite`` is True.
    """
    logging.info("Mirroring IPFS CID %s to local path %s", ipfs_cid, local_path)
    local_path.mkdir(parents=True, exist_ok=True)

    links = get_ipfs_dir_content(ipfs_cid)
    if not links:
        logging.warning("No content or links found for CID: %s", ipfs_cid)
        return

    for link in links:
        name = link["Name"]
        hash_val = link["Hash"]
        type_val = link["Type"]

        # Build POSIX‑style IPFS path for logging / future use
        full_ipfs_path = (
            (Path(current_ipfs_path) / name).as_posix()
            if current_ipfs_path
            else name
        )
        full_local_path = local_path / name

        if type_val == 0:  # File
            strm_path = full_local_path.with_name(full_local_path.name + ".strm")
            if strm_path.exists() and not overwrite:
                logging.info("Skipping existing .strm file: %s", strm_path)
                continue
            ipfs_url = f"{gateway}/ipfs/{hash_val}"
            logging.info("Creating .strm file: %s → %s", strm_path, ipfs_url)
            strm_path.write_text(ipfs_url)
        elif type_val == 1:  # Directory
            if recurse:
                logging.debug("Entering directory: %s", full_local_path)
                mirror_ipfs_directory(
                    hash_val,
                    full_local_path,
                    overwrite=overwrite,
                    recurse=recurse,
                    current_ipfs_path=full_ipfs_path,
                    gateway=gateway,
                )
            else:
                # Treat directory as a file: create .strm with its CID
                strm_path = full_local_path.with_name(full_local_path.name + ".strm")
                if strm_path.exists() and not overwrite:
                    logging.info("Skipping existing .strm file: %s", strm_path)
                    continue
                ipfs_url = f"{gateway}/ipfs/{hash_val}"
                logging.info(
                    "Creating .strm file for directory: %s → %s", strm_path, ipfs_url
                )
                strm_path.write_text(ipfs_url)

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mirror an IPFS directory locally as .strm files."
    )
    parser.add_argument(
        "cid", help="Root IPFS CID to mirror"
    )
    parser.add_argument(
        "output_dir",
        type=Path,
        help="Local directory where the mirror will be created",
    )
    parser.add_argument(
        "--gateway",
        default=IPFS_GATEWAY,
        help="Base HTTP gateway URL (default: %(default)s)",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing .strm files (default: do not overwrite)",
    )
    parser.add_argument(
        "--no-recurse",
        action="store_true",
        help="Do not recursively mirror directories; treat them as files with .strm containing CID",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="Increase logging verbosity (can be used multiple times)",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    log_level = logging.DEBUG if args.verbose > 0 else logging.INFO
    logging.basicConfig(level=log_level, format="%(levelname)s: %(message)s")

    mirror_ipfs_directory(
        ipfs_cid=args.cid,
        local_path=args.output_dir,
        overwrite=args.overwrite,
        recurse=not args.no_recurse,
        gateway=args.gateway,
    )
    logging.info("Mirroring complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

