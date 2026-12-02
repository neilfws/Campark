# Campark workflow

Working directory: `~/Documents/Campark`.

Final media directory: `~/Pictures/Photos/campark/<camera>/<deployment>`.

1. Ensure deployment information is complete in `data/deployments.csv`
1. Move image & video files to the appropriate location in `cameras` _e.g._ `cameras/t85-005/bvnp-dep019/`
1. Open `alter_campark_metadata.R` in RStudio and source the file
1. Open _e.g._ `exiftool_mp4.csv` in VS Code and fix any errors in date-time stamps
1. When satisified with the file run in directory 'output' _e.g._ `exiftool -csv=exiftool_mp4.csv -r -overwrite_original ../cameras`
1. Open `exiftool_skel.csv` in VS Code and edit the species information by viewing each video in turn
1. When satisified with the file run `exiftool -csv=exiftool_skel.csv -r -overwrite_original ../cameras`
1. To avoid same file name clashes when moving: for file in *.MP4; do mv "$file" "${file%.*}_$(date +%Y%m%d).${file#*.}" done
1. Move the image and video files to the appropriate final media directory
1. Import into Photos, taking care to import into the correct album _e.g._ `Campark/T85-004`

To generate CSV files with EXIF information from all image and video files:

```
exiftool -csv -r -ext mov ~/Pictures/Photos/campark > ~/Documents/Campark/data/campark_mov.csv
exiftool -csv -r -ext mp4 ~/Pictures/Photos/campark > ~/Documents/Campark/data/campark_mp4.csv
exiftool -csv -r -ext jpg ~/Pictures/Photos/campark > ~/Documents/Campark/data/campark_jpg.csv
```

# YouTube upload

1. Navigate to Channel content -> Content
1. In Settings, provide appropriate default Title and Description
1. Click 'Create' and upload videos 15 at a time
1. Edit each video using information in `exiftool_mp4.csv` and `exiftool_skel.csv`
1. Add video to appropriate playlist
1. Click through 'Next' to 'Publish'

Default titles and descriptions look like this:

```
2026-01-01 00:00:00/Wallabia bicolor/Swamp wallaby

Camera ID: Campark T85-004
Deployment ID: bvnp-dep023
Timestamp start: 2026-01-01 00:00:00
Organisms (count): Wallabia bicolor (1)
Notes: just visible top-left of frame
```

