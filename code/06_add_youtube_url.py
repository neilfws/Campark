# %%
import os
import sys
import logging
import pandas as pd
from pathlib import Path
from pyinaturalist import *
from dotenv import load_dotenv
from requests.exceptions import HTTPError, RequestException

# Loads variables from .env into the environment
load_dotenv()

# CONFIGURATION #
script_dir = Path(__file__).resolve().parent
data_dir = script_dir.parent / 'data'
output_dir = script_dir.parent / 'output'

# CSV file containing the following columns at minimum
# video_note,camera_id,deployment_id,species_guess,observation_id,description
# video note has the form: Original video: https://www.youtube.com/watch?v=YOUTUBE_VIDEO_ID
youtube_metadata = data_dir / 'obs_id_youtube_linked.csv'

# output from this script
# columns: observation_id, comment_id, created_at
processed_files = output_dir / 'youtube_processed_observations.csv'


# ignore e.g. if already uploaded
ignored_ids = []

# store these in .env
credentials = {
    'username'   : os.getenv('INATUSER'),
    'password'   : os.getenv('INATPWD'),
    'app_id'     : os.getenv('INATAPPID'),
    'app_secret' : os.getenv('INATAPPSECRET')
}

clear_cache()
client = iNatClient(creds=credentials)

# logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("observations_youtube.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)

logging.getLogger('pyinaturalist').setLevel('INFO')
# ------------- #

# %%
# read file with trail camera YouTube URLs
logging.info('START')

# read in files already processed if they exist
if processed_files.is_file():
    dataset_processed = pd.read_csv(processed_files)
else:
    dataset_processed = pd.DataFrame(columns=[
        'observation_id',
        'comment_id',
        'created_at'
        ])

logging.info('Reading linked observation YouTube data...')

youtube = pd.read_csv(youtube_metadata)
logging.info(f'read {youtube.shape[0]} rows')

logging.info('Removing ignored and processed observations...')
# ignored ids
youtube = youtube[~youtube['observation_id'].isin(ignored_ids)]
# already processed
youtube = youtube[~youtube['observation_id'].isin(dataset_processed['observation_id'])]

# add new columns
youtube['comment_id'] = pd.Series(dtype='Int64')
youtube['created_at'] = ''

if youtube.empty:
    logging.info('Nothing to upload - exiting')
    sys.exit(0)

# update observations and log
logging.info(f'Ready to update {youtube.shape[0]} observations')

# %%
# for each obs, update at iNat adding the youtube URL, dep ID and camera ID
# trail camera type 493
# trail camera name 1389
# camera trap (location) 6178


# testing
# youtube = youtube.head(50)

# %%

for row in youtube.itertuples():
    if pd.isna(row.description):
        description = row.video_note
    else:
        description = row.description + '\n\n' + row.video_note

        try:
            response = client.observations.update(
                observation_id=row.observation_id,
                description=description,
                observation_fields={ 493 : 'Campark', 1389 : row.camera_id, 6178 : row.deployment_id }
            )
            logging.info(f'Observation {row.observation_id} updated')
        except HTTPError as e:
            logging.info(f'Observation {row.observation_id} HTTP {e.response.status_code} error: {e.response.text}')

        # post a comment
        try:
            response = session.post(
                url='https://api.inaturalist.org/v1/comments',
                headers={
                    'Content-Type': 'application/json',
                    'Authorization': f'{get_access_token()}'
                    },
                json={
                    'comment': {
                        'parent_type': 'Observation',
                        'parent_id': row.observation_id,
                        'body': 'Link to original video added.'
                        }
                    }
            )
            youtube.at[row.Index, 'comment_id'] = response.json()['id']
            youtube.at[row.Index, 'created_at'] = response.created_at.strftime("%Y-%m-%d %H:%M:%S")
            logging.info(f"Posted comment {response.json()['id']}")
        except HTTPError as e:
            logging.info(f'Observation {row.observation_id} HTTP {e.response.status_code} error: {e.response.text}')

# write out processed files to CSV; append if exists
if processed_files.is_file():
    youtube[['observation_id', 'comment_id', 'created_at']].to_csv(processed_files, mode='a', index=False, header=False)
else:
    youtube[['observation_id', 'comment_id', 'created_at']].to_csv(processed_files, index=False)
logging.info(f'Wrote {youtube.shape[0]} rows to {processed_files}')

logging.info('END')
# %%
