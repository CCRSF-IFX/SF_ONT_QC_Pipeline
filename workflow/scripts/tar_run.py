#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modified script to tar files and append sequencing_summary.txt with the same path.
"""

import os
import shutil
import subprocess
import sys
import hashlib

def compute_md5(file_path):
    md5_hash = hashlib.md5()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            md5_hash.update(byte_block)
    return md5_hash.hexdigest()

def tar_run(path):
    runname = os.path.basename(path)
    runpath = "Basecalling"
    
    tmp_dir = os.path.join(runpath, runname, 'tmp_tar', runname)
    os.makedirs(tmp_dir, exist_ok=True)
    
    try:
        # Create symbolic links in the temporary directory
        pod5_link = os.path.join(tmp_dir, 'pod5')
        pod5_target = os.path.join(path, 'pod5')
        if os.path.exists(pod5_target):
            os.symlink(pod5_target, pod5_link)
        
        pod5_skip_link = os.path.join(tmp_dir, 'pod5_skip')
        pod5_skip_target = os.path.join(runpath, 'pod5_skip')
        if os.path.exists(pod5_skip_target):
            os.symlink(pod5_skip_target, pod5_skip_link)
        
        # Initial tarball creation (without compression)
        tar_filename = os.path.join(runpath, runname, f"{runname}.tar")
        tarsummary_log = os.path.join(runpath, runname, "tar_details.log")
        tarlog = os.path.join(runpath, runname, "tar.log")
        
        with open(tarsummary_log, 'w') as tarsummary, open(tarlog, 'w') as tarlog_file:
            subprocess.run(
                ['tar', '-hvcf', tar_filename, '-C', os.path.join(runpath, runname, 'tmp_tar'), runname],
                stdout=tarsummary,
                stderr=tarlog_file,
                check=True
            )
        
        # Check and append sequencing_summary.txt if available
        #sequencing_summary_target = os.path.join(runpath, 'sequencing_summary.txt')
        #if os.path.exists(sequencing_summary_target):
        #    with open(tarlog, 'a') as tarlog_file:
        #        subprocess.run(
        #            ['tar', '--append', '-f', tar_filename, '-C', runpath, 'sequencing_summary.txt'],
        #            stderr=tarlog_file,
        #            check=True
        #        )
        
        # Generate MD5 checksum file
        md5_checksum = compute_md5(tar_filename)
        md5_filename = f"{tar_filename}.md5"
        with open(md5_filename, 'w') as md5_file:
            md5_file.write(f"{md5_checksum}  {os.path.basename(tar_filename)}\n")
        print(f"MD5 checksum saved to: {md5_filename}")
        
    finally:
        # Clean up the temporary directory
        shutil.rmtree(os.path.join(runpath, runname, 'tmp_tar'))

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python tar_run.py <path>")
        sys.exit(1)
    
    path = sys.argv[1]
    if not os.path.isdir(path):
        print(f"Error: The specified path '{path}' is not a directory or does not exist.")
        sys.exit(1)
    
    tar_run(path)
