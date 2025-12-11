

#################################################
#                                               #
#               hydrosar_og.py                  # 
#                                               # 
#                                               # 
#               Micky Maganini                  # 
#################################################

################### Step 1: Import Packages ##############
#import hydrafloods
import requests 
import shutil 
import hyp3_sdk as sdk 
import hydrosar
from hydrosar.water_map import make_water_map 
import boto3 
from osgeo import gdal
from raster_ops import tif_merger                      # raster_ops.py local file
print("hello world")

############### Step 2: Gather User Input  ####################
date = input("Input your date of interest in YYYY-MM-dd format here):  ")
lon_min = input("Input your minimum longitude here (between -180 and 180:  ")
lat_min = input("Input your mminimum latitude here (between -90 and 90):  ")
lon_max = input("Input your maximum longitude here (between -180 and 180):  ")
lat_max = input("Input your maximum latitude here (between -90 and 90):  ")

username_hyp3 = input("Input your NASA Earthdata username here:  ")
password_hyp3 = input("Input your NASA Earthdata password here:  ")
description = input("Input a description of your region of interest here:  ")
print("Your Date of Interest is:", date)
print("Lower Left Coordnate Pair: {},{}".format(lon_min, lat_min))
print("Upper Right Coordinate Pair: {},{}".format(lon_max, lat_max))


################ Step 3: Obtain Sentinel-1 Granules   #################

print("\n Obtaining Sentinel-1 Granule IDs...")

granule_ids = []

cmr_url = "https://cmr.earthdata.nasa.gov/search/granules.json"

# Define  the search parameters 
params = {
	"bounding_box": f"{lon_min},{lat_min},{lon_max},{lat_max}",
	"temporal": f"{date}T00:00:00Z,{date}T23:59:59Z", 
	"provider": "ASF", 
	"page_size": 2000
}

# Make the request 
response = requests.get(cmr_url,  params=params)

# Check if the request was successful
if response.status_code == 200:
	data = response.json()
	granules = data.get("feed", {}).get("entry", [])
	
	if granules: 
		for granule in granules: 
			gran_title = granule["title"]
			if "-GRD_HD" in gran_title: 
				granule_ids.append(gran_title[:-7])
	else: 
		print("No Sentinel-1 GRD granules found")
else: 
	print("No S1 GRD granules for this time")

n_granules = len(granule_ids)
print(f"There are {n_granules} granules to download") 
print("Sentinel-1 Granule list:", granule_ids)

################ Step 4: Run RTC Processing ####################

# Login to Hyp3 
print("Radiometric Terrain Correction in progress...") 
hyp3 = sdk.HyP3(username=username_hyp3, password=password_hyp3)

names = [] 
vv_rasters = []
vh_rasters = []

for t in range(len(granule_ids)):
	mygran = granule_ids[t]
	print(mygran)
	t2=t+1
	print(f"Requesting Granule {t2} of {n_granules}")
	my_name = "my_granule"
	job = hyp3.submit_rtc_job(mygran,name=my_name,radiometry='gamma0',scale='power', resolution=30,dem_name='copernicus',include_dem=True,include_rgb=True, speckle_filter=True,dem_matching=False)
	job = hyp3.watch(job)

	product_zip = job.download_files()[0]
	shutil.unpack_archive(product_zip)
	vv_raster = str(product_zip.parent / product_zip.stem / f'{product_zip.stem}_VV.tif')
	vh_raster = str(product_zip.parent / product_zip.stem / f'{product_zip.stem}_VH.tif')
	
	vv_rasters.append(vv_raster)
	vh_rasters.append(vh_raster)

print("RTC Processing Complete")
print("Water Mapping in Progress")

for j in range(len(granule_ids)):
	my_vv_raster = vv_rasters[j]
	my_vh_raster = vh_rasters[j]
	make_water_map("water_extent_" + description + "pt" + str(j+1) + ".tif", my_vv_raster, my_vh_raster, tile_shape=(100,100), max_vv_threshold = -15.5, max_vh_threshold = -23.,hand_threshold=15.,hand_fraction=0.8)


print("Water Maps completed")

############### Merging Water Maps ######################
print("Merging Water Maps")
water_map_paths = []

for k in range(len(granule_ids)): 
	print(f"Creating Water Map {k+1} of {n_granules}")
	water_map_path = "water_extent_"+description+"pt"+str(k+1)+".tif"
	water_map_paths.append(water_map_path)
	print(water_map_paths)
	
if __name__ == "__main__": 
	tif_merger("merged_water_extent"+description+".tif", water_map_paths)
# Build a virtual raster 
#vrt = gdal.BuildVRT("/vsimem/temp.vrt", water_map_paths)

#gdal.Translate("water_extent_"+description+"_merged.tif", vrt)

print("Complete")
