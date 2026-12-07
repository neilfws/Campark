import os
import sys
import re
import json
import logging
import pandas as pd
from pathlib import Path
from pyinaturalist import *
from dotenv import load_dotenv
from requests.exceptions import HTTPError, RequestException

# Loads variables from .env into the environment
load_dotenv()

# CONFIGURATION #
# assume parent folder with code/ , data/ and /output
script_dir = Path(__file__).resolve().parent
data_dir = script_dir.parent / 'data'
output_dir = script_dir.parent / 'output'
# example path to still frame JPGs extracted using detect_animal.py
# for example I have:
# /Users/username/Pictures/Photos/campark/camera_id/deployment_id/*.mp4
# /Users/username/Pictures/Photos/campark/camera_id/deployment_id/frames/*.jpg
frames_dir = Path('/Users/username/Pictures/Photos/campark')
processed_files = output_dir / 'inat_uploader_processed_files.csv'

# deployments to ignore
# put deployment_id from data/deployments.csv here
ignored_deps = []

# species descriptions to ignore
# e.g. unidentified, species-level or multi-species separated by ;
ignored_species = 'Unidentified|sp.|;'

# full path file names to ignore e.g. if manually uploaded already 
ignored_files = []

# project ids
# for adding observations to a project
project_ids = {
    'trail_cameras_australia' : 254094,
    'trail_cameras_sydney' : 305398
}

# store these as ENV variables in ~/.env
credentials = {
    'username'   : os.getenv('INATUSER'),
    'password'   : os.getenv('INATPWD'),
    'app_id'     : os.getenv('INATAPPID'),
    'app_secret' : os.getenv('INATAPPSECRET')
}

client = iNatClient(creds=credentials)

# logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("inat_uploader.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)

logging.getLogger('pyinaturalist').setLevel('INFO')
# ------------- #

logging.info('START')

# read in files already processed if they exist
if processed_files.is_file():
    dataset_processed = pd.read_csv(processed_files)
else:
    dataset_processed = pd.DataFrame(columns=[
        'SourceFile'
        'Description',
        'CreateDate',
        'latitude',
        'longitude',
        'frame_path',
        'time_zone',
        'observation_id',
        'created_at'
        ])

# read deployments data
logging.info('Reading deployments data...')
deployments = pd.read_csv(data_dir / 'deployments.csv')
logging.info('read ' + str(deployments.shape[0]) + ' rows')

# read frame files and get prefix
logging.info('Reading still frame image files...')
frames = [file_path._str for file_path in frames_dir.rglob('*/*/frames/*.jpg') if file_path.is_file()]
dataset_frames = pd.DataFrame({'frame_path': frames})
dataset_frames['prefix'] = dataset_frames['frame_path'].str.replace(r'_frame.*$', '', regex=True)
dataset_frames['prefix'] = dataset_frames['prefix'].str.replace('/frames', '')
logging.info('read ' + str(dataset_frames.shape[0]) + ' rows')

# read MOV/MP4 files and get prefix
logging.info('Reading video files...')
videos = [file_path._str for file_path in frames_dir.rglob('*.[mM]*') if file_path.is_file()]
dataset_videos = pd.DataFrame({'SourceFile': videos})
dataset_videos['prefix'] = dataset_videos['SourceFile'].apply(lambda x: str(Path(x).with_suffix('')))
logging.info('read ' + str(dataset_videos.shape[0]) + ' rows')

# read exiftool output CSVs
logging.info('Reading video EXIF data from CSV files...')
dataset_mp4 = pd.read_csv(data_dir / 'campark_mp4.csv')
dataset_mov = pd.read_csv(data_dir / 'campark_mov.csv')

# select required columns
dataset_mov = dataset_mov[['SourceFile', 'FileType', 'CreateDate', 'Description', 'Comment']]
dataset_mp4 = dataset_mp4[['SourceFile', 'FileType', 'CreateDate', 'Description', 'UserComment']].rename(columns={'UserComment' : 'Comment'})

# and concatenate
dataset_mov_mp4 = pd.concat([dataset_mov, dataset_mp4])
logging.info('read ' + str(dataset_mov_mp4.shape[0]) + ' rows')

# join on prefix
logging.info('Joining datasets...')
dataset_videos_frames = pd.merge(dataset_videos, dataset_frames, on='prefix', how='inner')

# join with exiftool data
dataset_obs = pd.merge(dataset_videos_frames, dataset_mov_mp4, on='SourceFile', how='inner')

# finally join with deployments by ID
# regex will get deployment_id with current file paths
# e.g. /Users/neilsaunders/Pictures/Photos/campark/t85-001/bvnp-dep002/2022-06-19 17.19.39.mov
dataset_obs['deployment_id'] = dataset_obs['SourceFile'].apply(lambda x: re.search(r'\d+\/(.*?)\/', x).group(1))
dataset_obs = pd.merge(dataset_obs, deployments, on='deployment_id', how='inner')
logging.info('Initial observation dataset has ' + str(dataset_obs.shape[0]) + ' rows')

# now we can group on prefix or sourcefile to collect still frames for each video
# and create observations

# remove unidentified, species level and multiple species observations
dataset_obs_ignored_species = dataset_obs[dataset_obs['Description'].str.contains(ignored_species, na=False)]
logging.info('Observations with ignored species: ' + str(dataset_obs_ignored_species.shape[0]) + ' rows')

# remove unwanted deployments
dataset_obs_ignored_deployments = dataset_obs[dataset_obs['deployment_id'].isin(ignored_deps)]
logging.info('Observations with ignored deployments: ' + str(dataset_obs_ignored_deployments.shape[0]) + ' rows')

# remove unwanted files
dataset_obs_ignored_files = dataset_obs[dataset_obs['SourceFile'].isin(ignored_files)]
logging.info('Observations with ignored video files: ' + str(dataset_obs_ignored_files.shape[0]) + ' rows')

# remove files already processed
logging.info('Observations previously processed: ' + str(dataset_processed.shape[0]) + ' rows')


# combine all the observations to remove
# do processed files separately
rows_to_remove = [
    dataset_obs_ignored_species, 
    dataset_obs_ignored_deployments, 
    dataset_obs_ignored_files
    ]

dataset_obs_to_remove = pd.concat(rows_to_remove)

# final set of observations
dataset_obs_upload = (
    dataset_obs.merge(dataset_obs_to_remove.drop_duplicates(), how='left', indicator=True)
       .query('_merge == "left_only"')
       .drop(columns=['_merge'])
)

# and the processed files
dataset_obs_upload = dataset_obs_upload[~dataset_obs_upload['SourceFile'].isin(dataset_processed['SourceFile'])]

# quit if nothing new to upload
if dataset_obs_upload.empty:
    logging.info('Nothing to upload - exiting')
    sys.exit(0)

# aggregate images by prefix; rename columns and add additional data
dataset_obs_upload = dataset_obs_upload.groupby('prefix', as_index=False).agg(
    SourceFile=('SourceFile', 'first'),
    Description=('Description', 'first'),
    CreateDate=('CreateDate', 'first'),
    latitude=('latitude', 'first'),
    longitude=('longitude', 'first'),
    frame_path=('frame_path', list)
)

# finalise columns
dataset_obs_upload = dataset_obs_upload.drop(columns=['prefix'])
# fix timestamp
dataset_obs_upload['CreateDate'] = dataset_obs_upload['CreateDate'].apply(lambda x: x.replace(":", "-", 2))
dataset_obs_upload['time_zone'] = 'Australia/Sydney'
dataset_obs_upload['observation_id'] = pd.Series(dtype='Int64')
dataset_obs_upload['created_at'] = ''

# max 20 photos per observation: take first 20 if more
for row in dataset_obs_upload.itertuples():
    dataset_obs_upload.at[row.Index, 'frame_path'] = dataset_obs_upload.at[row.Index, 'frame_path'][0:19]

# drop rows without a description
dataset_obs_upload = dataset_obs_upload.dropna(subset=['Description'])

# create observations and log
logging.info('Ready to upload ' + str(dataset_obs_upload.shape[0]) + ' observations')

# upload
# dataset_obs_upload_testing = dataset_obs_upload.head()

for row in dataset_obs_upload.itertuples():
    try:
        response = client.observations.create(
            species_guess=row.Description,
            observed_on=row.CreateDate,
            time_zone=row.time_zone,
            latitude=row.latitude,
            longitude=row.longitude,
            local_photos=row.frame_path,
            tag_list='campark,trail camera,megadetector,pyinaturalist'
    )
        # need to fix 'A value is trying to be set on a copy of a slice from a DataFrame'
        dataset_obs_upload.at[row.Index, 'observation_id'] = response.id
        dataset_obs_upload.at[row.Index, 'created_at'] = response.created_at.strftime("%Y-%m-%d %H:%M:%S")

        # add to projects
        for project_id in project_ids.values():
            client.projects.add_observations(project_id=project_id, observation_ids=response.id)

        logging.info('Uploaded observation ' + str(response.id))
    except HTTPError as e:
        logging.info(f"HTTP {e.response.status_code} error: {e.response.text}")

# write out processed files to CSV; append if exists
if processed_files.is_file():
    dataset_obs_upload.to_csv(processed_files, mode='a', index=False, header=False)
else:
    dataset_obs_upload.to_csv(processed_files, index=False)

logging.info('Wrote ' + str(dataset_obs_upload.shape[0]) + ' rows to ' + str(processed_files))
logging.info('END')
