#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Jun 26 20:34:30 2024

@author: ccrsfifx
"""
import os
import shutil
import pandas as pd

# Constants
#EXCEL_PATH = "/mnt/ccrsf-active/SequencingFacility/R&D/Nanopore"
EXCEL_PATH = "/mnt/ccrsf-ifx/Software/scripts/bin/currentsnake/nanopore/new_pipes"
BASE_DIR = "/mnt/ccrsf-raw/nanopore/in"
ANALYSIS_PATH = "/mnt/ccrsf-static/nanopore"
SNAKEFILE_PATH = "/mnt/ccrsf-ifx/Software/scripts/bin/currentsnake/nanopore/new_pipes/ontqc"
FILE_PATH = "ONT_sample_tracking_backup.xlsx"
SHEET_NAME = "DNA"
KITNAMES = ['EXP-NBD103', 'EXP-NBD104', 'EXP-NBD114', 'EXP-NBD196', 'EXP-PBC001', 'EXP-PBC096', 'SQK-16S024', 'SQK-16S114-24', 'SQK-LWB001', 'SQK-MLK111-96-XL', 'SQK-MLK114-96-XL', 'SQK-NBD111-24', 'SQK-NBD111-96', 'SQK-NBD114-24', 'SQK-NBD114-96', 'SQK-PBK004', 'SQK-PCB109', 'SQK-PCB110', 'SQK-PCB111-24', 'SQK-PCB114-24', 'SQK-RAB201', 'SQK-RAB204', 'SQK-RBK001', 'SQK-RBK004', 'SQK-RBK110-96', 'SQK-RBK111-24', 'SQK-RBK111-96', 'SQK-RBK114-24', 'SQK-RBK114-96', 'SQK-RLB001', 'SQK-RPB004', 'SQK-RPB114-24', 'TWIST-16-UDI', 'TWIST-96A-UDI', 'VSK-PTC001', 'VSK-VMK001', 'VSK-VMK004', 'VSK-VPS001']

def generate_libcsv(experiment_name, sample_name, barcodes, runfolder):

    if len(barcodes) == 2:
        # Find the index to split the sample name in half
        split_index = len(sample_name) // 2
        sample_names = [sample_name[:split_index], sample_name[split_index + 1:]]
    else:
        sample_names = [sample_name]

    # Pair each sample name with its corresponding barcode
    sample_barcode_pairs = zip(sample_names, barcodes)

    for sample_pair, barcode in sample_barcode_pairs:
        rows = []
        # Construct the base directory path
        base_path = os.path.join(BASE_DIR, experiment_name, sample_name)

        # List directories (run folders) within the base path
        if os.path.exists(base_path):
            run_folders = [d for d in os.listdir(base_path) if os.path.isdir(os.path.join(base_path, d)) and "DS_Store" not in d]

            # Add each run folder to the rows list
            for run in run_folders:
                run_path = os.path.join(base_path, run)
                rows.append([sample_name, sample_pair, run, run_path, barcode])
        else:
            print(f"Path {base_path} does not exist.")

        # Create a new DataFrame with the collected rows
        output_df = pd.DataFrame(rows, columns=['Sample_ID', 'Sample', 'run', 'path', 'barcode'])

        # Write the new DataFrame to the output CSV file
        output_df.to_csv(os.path.join(runfolder, f"{sample_pair}.library.csv"), index=False)
    
    return True

def create_runfolder(project, kit, application):
    # Determine the appropriate "Analysis" folder name
    analysis_folder_number = 0
    while True:
        analysis_folder_name = f"Analysis{analysis_folder_number}"
        new_folder_path = os.path.join(ANALYSIS_PATH, project, analysis_folder_name, project)
        if not os.path.exists(new_folder_path):
            break
        analysis_folder_number += 1

    os.makedirs(new_folder_path, exist_ok=True)

    # Copy the Snakefile and submit.sh from the script path to the new run folder
    snakefile_src = os.path.join(SNAKEFILE_PATH, "Snakefile")
    submit_sh_src = os.path.join(SNAKEFILE_PATH, "submit.sh")
    shutil.copy(snakefile_src, os.path.join(new_folder_path, "Snakefile"))
    shutil.copy(submit_sh_src, os.path.join(new_folder_path, "submit.sh"))

    # Create a config.py file in the new run folder

    config_path = os.path.join(new_folder_path, "config.py")
    with open(config_path, 'w') as config_file:
        config_file.write(f'rawdata="Basecalling"\n')
        config_file.write(f'analysis="{new_folder_path}"\n')
        config_file.write(f'reference="hg38"\n')
        config_file.write(f'project_name="{project}"\n')
        config_file.write(f'sample_name="samplename.library.csv"\n')
        config_file.write(f'dna_rna="dna"\n')
        if kit in KITNAMES:
            config_file.write(f'barcode="TRUE"\n')
        else:
            config_file.write(f'barcode="FALSE"\n')
        config_file.write(f'kit_name="{kit}"\n')
        config_file.write(f'archive="pod5"\n')
        config_file.write(f'application="{application}"\n')    

    return new_folder_path

def update_excel_with_processed_status(excel_path, sheet_name, df):
    df.to_excel(excel_path, sheet_name=sheet_name, index=False)

def main():
    # Read the Excel file
    df = pd.read_excel(os.path.join(EXCEL_PATH, FILE_PATH), sheet_name=SHEET_NAME)
    df = df.applymap(lambda x: x.strip() if isinstance(x, str) else x)
    workpath = ""

    # Filter rows with 'ready' in the Comment column
    filtered_df = df[df['Comment'].str.contains('ready', na=False)]
    
    if len(filtered_df) > 0:
        unique_experiment_names = filtered_df['Experiment name'].unique()
        unique_kit_names = filtered_df['Seq kit ID'].unique()
        unique_application_names = filtered_df['Application'].unique()
        if len(unique_experiment_names) == 1 and len(unique_kit_names) == 1:            
            workpath = create_runfolder(unique_experiment_names[0], unique_kit_names[0].replace(".", "-"), unique_application_names)

            # Process each row in the filtered DataFrame
            for idx, row in filtered_df.iterrows():
                experiment_name = row['Experiment name']
                sample_name = row['Sample name']
                barcode = row['Barcode']
                if pd.notna(row['Barcode']):
                    barcodes = barcode.split("_")
                else:
                    barcodes = ['']
                
                if generate_libcsv(experiment_name, sample_name, barcodes, workpath):
                    df.at[idx, 'Comment'] = 'processed'
                    print (f"{experiment_name}, {sample_name}, {barcodes}")
        else:
            print("Please make sure all samples are under one project, and with the same kit ID")
            exit(0)

    if os.path.isdir(workpath):
        filtered_df.to_csv(os.path.join(os.path.dirname(workpath), f"{unique_experiment_names[0]}.metadata.txt"), index=False)
        os.chdir(workpath)
        print ('sbatch submit.sh')

    # Save the updated DataFrame back to the Excel file
    update_excel_with_processed_status(os.path.join(EXCEL_PATH, FILE_PATH), SHEET_NAME, df)

if __name__ == "__main__":
    main()
