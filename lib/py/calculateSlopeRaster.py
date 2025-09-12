import arcpy
# preparation of sloperaster from demraster
def calculateSlopeRaster(demraster,sloperaster):
	print("Calculating slope from DEM raster:"+demraster)
	arcpy.env.snapRaster = demraster
	arcpy.env.extent = demraster
	arcpy.env.cellSize = demraster
	arcpy.env.overwriteOutput = True
	arcpy.gp.Slope_sa(demraster,sloperaster,"PERCENT_RISE","1")
	print("Slope calculated. Slope raster file:"+sloperaster)
