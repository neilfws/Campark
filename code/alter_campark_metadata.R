library(dplyr)
library(readr)
library(purrr)
library(stringr)
library(magick)
library(gtools)

### alter_campark_metadata.R
# code to create CSV files with timestamps and GPS data from Campark images and videos
# metadata is then added back to the files using exiftool
# GPS data is read from CSV file deployments.csv
#
# sample data
# camera_id,camera_model,deployment_id,latitude,longitude,elevation
# tp85-001,Campark T85,bvnp-dep001,-33.66317510973525,151.1039913227815,159
#
# ffmpeg is used to extract the first frame from video files as a still image
# then magick is used to run OCR on the timestamps
# the resulting text is parsed for the timestamp information
#
# the output is CSV files which can be edited and then
# used as input to exiftool to alter JPG and video metadata

### CONFIGURATION ###
# change these as required
BASEDIR <- "~/Dropbox/projects/github_projects/Campark"
DATADIR <- paste0(BASEDIR, "/", "data")
OBSVDIR <- paste0(BASEDIR, "/", "cameras")
OUTPDIR <- paste0(BASEDIR, "/", "output")
DEPFILE <- paste0(DATADIR, "/", "deployments.csv"
SKLFILE <- paste0(OUTPDIR, "/", "exiftool_skel.csv")
JPGFILE <- paste0(OUTPDIR, "/", "exiftool_jpg.csv")
# mov files no longer used - native format is mp4
# MOVFILE <- paste0(OUTPDIR, "/", "exiftool_mov.csv")
MP4FILE <- paste0(OUTPDIR, "/", "exiftool_mp4.csv")
### ------------- ###

# check path for ffmpeg
stopifnot("Required executable 'ffmpeg' was not found on PATH." = nzchar(Sys.which("ffmpeg")))

# get deployment data
deployments <- read_csv(DEPFILE)

# get file names
files <- list.files(OBSVDIR, full.names = TRUE, recursive = TRUE)
files_df <- tibble(SourceFile = files)

# function to get date and time
extract_datetime <- function(imgfile) {
  ocr_data <- image_read(imgfile) %>% 
    image_crop('1795x65', gravity = "southeast") %>% 
    image_negate() %>% 
    image_convert(type = "grayscale") %>% 
    image_ocr_data(options = list(tessedit_char_whitelist = '%0123456789/-:CFamPrkT '))
  
  ts_date <- ocr_data$word[str_detect(ocr_data$word, "^\\d{4}\\/\\d{2}\\/\\d{2}$")]
  ts_time <- ocr_data$word[str_detect(ocr_data$word, "^\\d{2}:\\d{2}:\\d{2}$")]
  
  dt <- paste0(ts_date, " ", ts_time)
  # ocr now seems to get date and time twice?
  dt <- ifelse(length(dt) > 1, unique(dt), dt)
  dt <- ifelse(nchar(dt) == 19, dt, "")
  dt
}

# function to get deployment from path
get_deployment <- function(imgfile) {
  split_path(imgfile)[2]
}

# function to get 1st frame of mp4 file
extract_frame <- function(vidfile) {
  outfile <- paste0("'", vidfile, ".jpg'")
  cmd <- paste0("ffmpeg -y -i '", vidfile, "' -vframes 1 ", outfile)
  system(cmd)
  
  outfile <- gsub("'", "", outfile)
  outfile
}

# function to generate a skeleton file for adding species and count
write_skeleton_csv <- function(filenames_df) {
  filenames_df <- filenames_df %>% 
    mutate(UserComment = "n_individuals:1",
           Description = "Wallabia bicolor")
  
  filenames_df %>% 
    write_csv(SKLFILE)
}

# process files
# images
files_df_jpg <- files_df %>% 
  filter(str_detect(SourceFile, "(?i)\\.jpg")) %>% 
  mutate(DateTimeOriginal = map_chr(SourceFile, extract_datetime),
         deployment_id = map_chr(SourceFile, get_deployment)) %>% 
  left_join(deployments) %>% 
  mutate(GPSLatitudeRef = "S", GPSLongitudeRef = "E") %>% 
  select(SourceFile, Model = camera_model, DateTimeOriginal, GPSLatitude = latitude, GPSLongitude = longitude, GPSAltitude = elevation, GPSLatitudeRef, GPSLongitudeRef)

# write csv
files_df_jpg %>% 
  write_csv(JPGFILE)


# video
files_df_mp4 <- files_df %>% 
  filter(str_detect(SourceFile, "(?i)\\.mp4")) %>% 
  mutate(FrameFile = map_chr(SourceFile, extract_frame),
         CreateDate = map_chr(FrameFile, extract_datetime),
         deployment_id = map_chr(SourceFile, get_deployment)) %>% 
  left_join(deployments) %>% 
  mutate(GPSCoordinates = paste(latitude, longitude, elevation, sep = ",")) %>% 
  select(SourceFile, FrameFile, `Keys:Model` = camera_model, `Keys:CreationDate` = CreateDate, `Keys:GPSCoordinates` = GPSCoordinates)

unlink(files_df_mp4$FrameFile)

# write csv
files_df_mp4 %>% 
  select(-FrameFile) %>% 
  write_csv(MP4FILE)

# write the skeleton file for other alterations
write_skeleton_csv(files_df)
