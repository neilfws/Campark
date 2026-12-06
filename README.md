# Campark

## Introduction
Code to process images and video from Campark trail cameras.

Unlike my other Github projects, this one is not "fully reproducible" - that is, other users will not be able to download it and run the code to get results, without making some modifications. It is customised to my local environment; however, I'm providing the code in the hope that it will be useful to others.

## Project Summary
My local environment is organised like so:

```
Campark
├── cameras
│   ├── t85-001
│   │   ├── bvnp-dep001
│   ├── t85-002
│   │   ├── bvnp-dep011
├── code
│   ├── 03_trail_camera_data_dashboard_example.Rmd
│   ├── alter_campark_metadata.R
│   ├── detect_animal.py
├── data
│   ├── campark_jpg.csv
│   ├── campark_mov.csv
│   ├── campark_mp4.csv
│   ├── deployments.csv
├── docs
│   └── campark_workflow.md
├── output
│   ├── exiftool_jpg.csv
│   ├── exiftool_mov.csv
│   ├── exiftool_mp4.csv
│   ├── exiftool_skel.csv
```

Each of my Campark cameras is named _e.g._ `t85-001`. When a camera is deployed to a site, I create a deployment ID _e.g._ `bvnp-dep001`.

Images and videos are stored in a directory named after the deployment ID. Deployment information is stored in the file `data/deployments.csv`. It looks like this (exact coordinates removed from this example):

```
camera_id,camera_model,deployment_id,latitude,longitude,elevation
tp85-001,Campark T85,bvnp-dep001,-33,151,159
tp85-001,Campark T85,bvnp-dep002,-33,151,159
```

## Workflow
The workflow for processing image and video files is described in `docs/campark_workflow.md`. Since Campark cameras do not generate GPS metadata, and timestamps are lost when files are transferred over WiFi, R code `code/alter_campark_metadata.R` is used to generate CSV files with the missing metadata. The `exiftool` program is then used to add this metadata back to the files.

A CSV file `output/exiftool_skel.csv` is edited and again supplied to `exiftool` to add additional metadata with species names and number of individuals.

When all the metadata has been added, image and video files can be archived _e.g._ in Apple Photos, and/or [uploaded to YouTube](https://www.youtube.com/@SecondarySuccessionVideo/playlists).

`exiftool` is used once more to dump metadata to CSV files in the `data/` directory. These are used as input to an R/Markdown file - example `code/03\_trail_camera_data_dashboard_example.Rmd` - which generates a dashboard view of the observations.

![](docs/dashboard.png)

## iNaturalist
As [iNaturalist](https://www.inaturalist.org) does not accept video files, `code/detect_animal.py` is used to extract still frames from Campark videos. These can then be linked back to the deployment data to create observations suitable for upload to iNaturalist.

### TrailCamUploader
I have registered an iNaturalist application named `TrailCamUploader`, which uses the [pyinaturalist](https://github.com/pyinat/pyinaturalist) package to automate uploading of trail camera images to iNaturalist.

Example code can be found in [05_inat_uploader.py](https://github.com/neilfws/Campark/blob/main/code/05_inat_uploader.py).

Once again, this is heavily customised for my local setup, but is provided in the hope that it's useful to others.
