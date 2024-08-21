import os
import sys
import argparse
import subprocess
import pandas as pd
from datetime import datetime, date

# Global variables
fmetadata = None
fanalysis = None
fproject = None
archive = None
in_path = os.getcwd()
path_python_scripts = "/mnt/ccrsf-static/Analysis/chenx3/ONT_QC/workflow/scripts"

def parse_arguments():
    global fmetadata, fanalysis, fproject, archive

    parser = argparse.ArgumentParser(description="Read metadata and generate JSON files for collections and objects.")
    parser.add_argument("-m", "--metadata", metavar="metadata.txt", dest="fmetadata", type=str,
                        required=False, help="Input metadata.txt (optional). If unavailable, a template will be generated.")
    parser.add_argument("-af", "--analysis", metavar="analysis_folder", dest="analysis", type=str,
                        required=False, help="Analysis folder (optional)")
    parser.add_argument("-p", "--projectName", metavar="project_name", dest="fprojectName", type=str,
                        required=False, help="Project name (optional). If unavailable, the run name will be used.")
    parser.add_argument("-a", "--archive", metavar="farchive", dest="farchive", type=str,
                        required=True, help="File to archive (pod5 or all). If unavailable, 'all' will be used.")
    parser.add_argument("--skipDME", action="store_true", help="Skip uploading to DME, only creating PI folder structure")
    args = parser.parse_args()

    fmetadata = args.fmetadata
    fanalysis = args.analysis.rstrip("/") if args.analysis else None
    fproject = args.fprojectName
    archive = args.farchive

class Sample:
    def __init__(self, attributes, values):
        self.attribute2value = {attr: val if val else "Unspecified" for attr, val in zip(attributes, values)}
        self.flag = 1

    def add_attribute(self, attribute, value):
        self.attribute2value[attribute] = value

    def get_attribute(self, attribute):
        return self.attribute2value.get(attribute, "Unspecified")

def load_metadata():
    dtype = {'Sample name': str}
    data = pd.read_csv(fmetadata, header=0, delimiter=',', dtype=dtype)

    attributes = ['PIName', 'PIfirstName', 'PIlastName', 'LabContact', 'BAContact', 'Project_date', 'Platform', 'Application']
    values = []

    PIName = data['Principale Investigator'][0]
    PIfirstName = PIName.split(" ")[0]
    PIlastName = PIName.split(" ")[-1]
    values.extend([PIName, PIfirstName, PIlastName])
    
    values.append(data['Lab contact'][0])
    values.append(data['Bioinformatis contact'][0])

    date_string = data['Run start date '][0]
    date_formats = ['%m/%d/%y', '%m/%d/%Y', '%Y-%m-%d']
    Project_date = None

    for date_format in date_formats:
        try:
            Project_date = datetime.strptime(date_string.split()[0], date_format).strftime('%Y-%m-%d')
            break
        except ValueError:
            continue

    if Project_date is None:
        raise ValueError(f"Date format for '{date_string}' is not recognized.")
    
    values.append(Project_date)
    values.append(data['FC product code'][0])
    values.append(data['Application'][0])

    sample = Sample(attributes, values)

    print(sample.get_attribute('Project_date'), sample.get_attribute('Platform'), sample.get_attribute('Application'))

    return sample

def read_sample_files():
    sample_files = [csv_file for csv_file in os.listdir(fanalysis) if csv_file.endswith(".library.csv")]
    samplerun = []

    for library_file in sample_files:
        with open(f'{fanalysis}/{library_file}', 'r') as file:
            for line in file.readlines():
                if not line.startswith("Sample_ID,Sample,run,path"):
                    sample_now, _, run_now, path = line.rstrip().split(",")[0:4]
                    sample_run_now = f"{sample_now}|{run_now}"
                    samplerun.append(sample_run_now)
    return list(set(samplerun))

def config_working_directory(project_name, sample):
    path_hpc_dme_clu = '/mnt/ccrsf-ifx/Software/tools/HPC_DME_APIs'

    with open("dm_register_directory.sh", "w") as out:
        out.write("#!/bin/bash\n")
        out.write("#SBATCH --partition=norm\n")
        out.write("#SBATCH --job-name=dm_register_directory\n")
        out.write("#SBATCH --nodes=1\n")
        out.write("#SBATCH --ntasks=16\n")
        out.write("#SBATCH --mem-per-cpu=16g\n")
        out.write("#SBATCH --time=100:00:00\n")
        out.write("#SBATCH --mail-type=END\n")
        out.write("#SBATCH --no-requeue\n")

        cmd_upload = (
            f"module load java/11\n"
            f"export HPC_DM_UTILS={path_hpc_dme_clu}/utils\n"
            f"source $HPC_DM_UTILS/functions\n"
        )
        
        pi_name_path = f"{sample.get_attribute('PIfirstName')}_{sample.get_attribute('PIlastName')}"
        register_path = f"PI_Lab_{pi_name_path}"

        if not os.path.exists(register_path):
            os.mkdir(register_path)
        create_pilab_json(pi_name_path, sample.get_attribute('PIName'))
        cmd_upload += f"dm_register_collection {register_path}.metadata.json /FNL_SF_Archive/{register_path}\n"

        register_path += f"/Project_{project_name}"
        if not os.path.exists(register_path):
            os.mkdir(register_path)
        create_project_json(register_path, project_name, sample.get_attribute('LabContact'), sample.get_attribute('BAContact'), sample.get_attribute('Project_date'))
        cmd_upload += f"dm_register_collection {register_path}.metadata.json /FNL_SF_Archive/{register_path}\n"

        cmd_upload = handle_analysis_files(register_path, cmd_upload, sample.get_attribute('Application'))
        cmd_upload = handle_unaligned_samples(register_path, cmd_upload, sample.get_attribute('Application'))
        out.write(cmd_upload)

def handle_unaligned_samples(register_path, cmd_upload, Application):
    rawfilelist = ''
    register_rawpod5_path = f'{register_path}/Raw_pod5'
    cmd_upload += f'dm_register_collection {register_rawpod5_path}.metadata.json /FNL_SF_Archive/{register_rawpod5_path}\n'
    if not os.path.exists(register_rawpod5_path):
        os.mkdir(register_rawpod5_path)
        today = datetime.today().strftime('%Y-%m-%d')
        create_flowcell_json(register_rawpod5_path, "pod5", "nanopore", today, "combined", Application)

        samplerun_in_metadata = read_sample_files()
        for samplerun in samplerun_in_metadata:
            samplename, runname = samplerun.split("|")
        
            register_sample_path = f'{register_rawpod5_path}/{samplename}'
            cmd_upload += f'dm_register_collection {register_sample_path}.metadata.json /FNL_SF_Archive/{register_sample_path}\n'
            if not os.path.exists(register_sample_path):
                os.mkdir(register_sample_path)
                create_sample_json(register_sample_path, samplename)

            runfile_path = os.path.join(in_path, fproject, "Basecalling", runname, runname + ".tar")
            if os.path.isfile(runfile_path) and os.path.isfile(runfile_path + ".md5"):
                register_run_path = f'{register_sample_path}/{runname}.tar'
                subprocess.run(['ln', '-sf', runfile_path, register_run_path], check=True)
                subprocess.run(['ln', '-sf', runfile_path + '.md5', register_run_path + '.md5'], check=True)               
                create_object_json(register_sample_path, runname, "raw") 
                rawfilelist += f"{register_run_path}\n"
                rawfilelist += f"{register_run_path}.md5\n"                
            else:
                print(f"{runfile_path} is not exist, please check the path and file")
        
            runfile_summary_path = os.path.join(in_path, fproject, "Basecalling", runname, f'sequencing_summary_{runname}.txt')
            if os.path.isfile(runfile_summary_path) and os.path.isfile(runfile_summary_path + ".md5"):
                register_run_summary_path = f'{register_sample_path}/sequencing_summary_{runname}.txt'
                subprocess.run(['ln', '-sf', runfile_summary_path, register_run_summary_path], check=True)
                subprocess.run(['ln', '-sf', runfile_summary_path + ".md5", register_run_summary_path + ".md5"], check=True)               
                create_object_json(register_sample_path, runname, "summary") 
                rawfilelist += f"{register_run_summary_path}\n"
                rawfilelist += f"{register_run_summary_path}.md5\n"                
            else:
                print(f"{runfile_path} is not exist, please check the path and file")

        cmd_upload = handle_fastq_combination(register_path, cmd_upload, rawfilelist, Application)
    
    return cmd_upload

def handle_analysis_files(register_path, cmd_upload, Application):
    analysisfilelist = ''
    register_analysis_path = f'{register_path}/Analysis_combined'
    cmd_upload += f'dm_register_collection {register_analysis_path}.metadata.json /FNL_SF_Archive/{register_analysis_path}\n'
    if not os.path.exists(register_analysis_path):
        os.mkdir(register_analysis_path)

    today = datetime.today().strftime('%Y-%m-%d')
    create_flowcell_json(register_analysis_path, "Analysis", "nanopore", today, "combined", Application)

    multiqc_file = f'{fproject}.multiqc.html'
    source_multiqc = os.path.join(fanalysis, multiqc_file)
    destination_multiqc = f"{register_analysis_path}/{multiqc_file}"
    subprocess.check_output(f'cp "{source_multiqc}" "{destination_multiqc}"', shell=True)
    analysisfilelist += f"{register_analysis_path}/{multiqc_file}\n"
    create_object_json(register_analysis_path, multiqc_file, "combined")

    excel_file = f'{fproject}.xlsx'
    source_excel = os.path.join(os.getcwd(), excel_file)
    destination_excel = f"{register_analysis_path}/{excel_file}"
    subprocess.check_output(f'cp "{source_excel}" "{destination_excel}"', shell=True)
    analysisfilelist += f"{register_analysis_path}/{excel_file}\n"
    create_object_json(register_analysis_path, excel_file, "combined")

    with open("FileList.txt", "w") as out_filelist:
        out_filelist.write(f'{analysisfilelist}')
    
    return cmd_upload

def handle_fastq_combination(register_path, cmd_upload, rawfilelist, Application):
    register_fastq_path = f'{register_path}/Fastq_combined'
    cmd_upload += f'dm_register_collection {register_fastq_path}.metadata.json /FNL_SF_Archive/{register_fastq_path}\n'
    if not os.path.exists(register_fastq_path):
        os.mkdir(register_fastq_path)

    today = datetime.today().strftime('%Y-%m-%d')
    create_flowcell_json(register_fastq_path, "fastq", "nanopore", today, "combined", Application)

    samples = [csvs.split(".library.csv")[0] for csvs in os.listdir(fanalysis) if csvs.endswith(".library.csv")]

    for sample in samples:
        sample_path = f"{os.getcwd()}/{fanalysis}/Sample_{sample}"
        source_fq = os.path.join(sample_path, f"{sample}.fastq.gz")
        destination_fq = f"{register_fastq_path}/{sample}.fastq.gz"
        if os.path.isfile(source_fq) and os.path.isfile(source_fq + ".md5"):       
            subprocess.run(['ln', '-sf', source_fq, destination_fq], check=True)
            subprocess.run(['ln', '-sf', source_fq + ".md5", destination_fq + ".md5"], check=True)
            rawfilelist += f"{register_fastq_path}/{sample}.fastq.gz\n"
            rawfilelist += f"{register_fastq_path}/{sample}.fastq.gz.md5\n"
            create_object_json(register_fastq_path, sample, "combined")
        else:
            print(f"{source_fq} or the md5 file is not exist, please check the path and files")

    with open("FileList.txt", "a") as out_filelist:
        out_filelist.write(f'{rawfilelist}')
    
    cmd_upload += "dm_register_directory -s -l FileList.txt . /FNL_SF_Archive 1>> csafe_FileList.log 2>> csafe_FileList.err\n"
    cmd_upload += "python /mnt/ccrsf-ifx/Software/scripts/bin/dme_check.py FileList.txt 1> FileList_dme_check.txt\n"
    
    return cmd_upload
    
def determine_machine(runnames):
    if "P2S-" in runnames[0]:
        instrument = runnames[0].split("_")[3]
        return f"PromethION 2 Solo {instrument}"
    return "PromethION 24 PCA100194"

def create_pilab_json(pi_path, pi_name):
    with open(f"PI_Lab_{pi_path}.metadata.json", "w") as out:
        out.write("{\"metadataEntries\":[\n"
                  f"    {{\"attribute\":\"collection_type\",\"value\":\"PI_Lab\"}},\n"
                  f"    {{\"attribute\":\"data_owner_designee\",\"value\":\"{pi_name}\"}},\n"
                  f"    {{\"attribute\":\"data_generator\",\"value\":\"Zhao, Yongmei\"}},\n"
                  f"    {{\"attribute\":\"data_owner\",\"value\":\"{pi_name}\"}}\n"
                  "    ]\n}")

def create_project_json(project_path, project_name, LabContact, BAContact, Project_date):
    nas_no = project_name.split("_")[1]
    today = date.today().isoformat()
    with open(f"{project_path}.metadata.json", "w") as out:
        out.write("{\"metadataEntries\":[\n"
                  f"    {{\"attribute\":\"collection_type\",\"value\":\"Project\"}},\n"
                  f"    {{\"attribute\":\"project_id_CSAS_NAS\",\"value\":\"{nas_no}\"}},\n"
                  f"    {{\"attribute\":\"project_name\",\"value\":\"{project_name}\"}},\n"
                  f"    {{\"attribute\":\"contact_name\",\"value\":\"{LabContact}\"}},\n"
                  f"    {{\"attribute\":\"bioinformatics_contact\",\"value\":\"{BAContact}\"}},\n"
                  f"    {{\"attribute\":\"project_start_date\",\"value\":\"{Project_date}\"}},\n"
                  f"    {{\"attribute\":\"project_completed_date\",\"value\":\"{today}\"}},\n"
                  f"    {{\"attribute\":\"grant_funding_agent\",\"value\":\"NIH\"}}\n"
                  "    ]\n}")

def create_sample_json(sample_path, sample_name):
    with open(f"{sample_path}.metadata.json", "w") as out:
        out.write("{\"metadataEntries\":[\n"
                  f"    {{\"attribute\":\"collection_type\",\"value\":\"Sample\"}},\n"
                  f"    {{\"attribute\":\"sample_id\",\"value\":\"{sample_name}\"}},\n"
                  f"    {{\"attribute\":\"sample_name\",\"value\":\"{sample_name}\"}},\n"
                  "    {\"attribute\":\"initial_sample_concentration_ngul\",\"value\":\"Unspecified\"},\n"
                  "    {\"attribute\":\"initial_sample_volume_ul\",\"value\":\"Unspecified\"},\n"
                  "    {\"attribute\":\"library_id\",\"value\":\"Unspecified\"},\n"
                  "    {\"attribute\":\"library_lot\",\"value\":\"Unspecified\"},\n"
                  "    {\"attribute\":\"sfqc_library_concentration_nM\",\"value\":\"Unspecified\"},\n"
                  "    {\"attribute\":\"sfqc_library_size\",\"value\":\"Unspecified\"},\n"
                  "    {\"attribute\":\"source_id\",\"value\":\"Unspecified\"},\n"
                  "    {\"attribute\":\"source_name\",\"value\":\"Unspecified\"},\n"
                  "    {\"attribute\":\"source_organism\",\"value\":\"Unspecified\"},\n"
                  "    {\"attribute\":\"source_provider\",\"value\":\"Unspecified\"}\n"
                  "    ]\n}")

def create_flowcell_json(flowcell_path, flowcell_id, instrument, run_date, runid, Application):
    with open(f"{flowcell_path}.metadata.json", "w") as out:
        out.write("{\"metadataEntries\":[\n"
                  f"    {{\"attribute\":\"collection_type\",\"value\":\"Flowcell\"}},\n"
                  f"    {{\"attribute\":\"flowcell_id\",\"value\":\"{flowcell_id}\"}},\n"
                  f"    {{\"attribute\":\"run_name\",\"value\":\"{runid}\"}},\n"
                  f"    {{\"attribute\":\"run_date\",\"value\":\"{run_date}\"}},\n"
                  f"    {{\"attribute\":\"sequencing_platform\",\"value\":\"{instrument}\"}},\n"
                  f"    {{\"attribute\":\"sequencing_application_type\",\"value\":\"{Application}\"}},\n"
                  "    {\"attribute\":\"read_length\",\"value\":\"Unspecified\"},\n"
                  "    {\"attribute\":\"pooling\",\"value\":\"Unspecified\"}\n"
                  "    ]\n}")

def create_object_json(flowcell_path, sample_name, flowcell_id):
    if "/Fastq" in flowcell_path:
        file_name = f"{sample_name}.fastq.gz"
        file_type = "gz"
        file_comp = "Compressed"
    elif "/Raw_pod5" in flowcell_path:
        if flowcell_id == "raw":
            file_name = f"{sample_name}.tar"
            file_type = "tar"
            file_comp = "Compressed"
        if flowcell_id == "summary":
            file_name = f"sequencing_summary_{sample_name}.txt"
            file_type = "txt"
            file_comp = "Not Compressed"            
    elif "Analysis_combined" in flowcell_path:
        if "multiqc" in sample_name:
            file_name = sample_name
            file_type = "html"
            file_comp = "Not Compressed"
        elif "xlsx" in sample_name:
            file_name = sample_name
            file_type = "xlsx"
            file_comp = "Not Compressed"
    else:
        file_name = "unknown"
        file_type = "unknown"
        file_comp = "Not Compressed"

    with open(f"{flowcell_path}/{file_name}.metadata.json", "w") as out:
        out.write("{\"metadataEntries\":[\n"
                  f"    {{\"attribute\":\"object_name\",\"value\":\"{file_name}\"}},\n"
                  f"    {{\"attribute\":\"file_type\",\"value\":\"{file_type}\"}},\n"
                  "    {\"attribute\":\"reference_genome\",\"value\":\"NA\"},\n"
                  "    {\"attribute\":\"reference_annotation\",\"value\":\"NA\"},\n"
                  "    {\"attribute\":\"software_tool\",\"value\":\"NA\"},\n"
                  f"    {{\"attribute\":\"data_compression_status\",\"value\":\"{file_comp}\"}}\n"
                  "    ]\n}")

    md5_file = f"{file_name}.md5"
    with open(f"{flowcell_path}/{md5_file}.metadata.json", "w") as out:
        out.write("{\"metadataEntries\":[\n"
                  f"    {{\"attribute\":\"object_name\",\"value\":\"{md5_file}\"}},\n"
                  "    {\"attribute\":\"file_type\",\"value\":\"txt\"},\n"
                  "    {\"attribute\":\"software_tool\",\"value\":\"md5sum\"}\n"
                  "    ]\n}")

def main():
    parse_arguments()
    sample = load_metadata()
    config_working_directory(fproject, sample)

if __name__ == "__main__":
    main()
