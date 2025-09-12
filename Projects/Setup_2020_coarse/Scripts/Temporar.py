
import sys, os
import pickle
import settings
import sqliteSetup
import catchments
import GISoperations
import config_utilities
import PG_helper
import numpy as np  
import geopandas as gpnd
#import calibration, regionalization


if config_utilities.options.config != None and os.path.exists(config_utilities.options.config):
	print("Merging settings from file:", config_utilities.options.config)
	config_utilities.merge_settings(config_utilities.options.config)

#PGDBhost = DebugingOptions.PGDBhost

print("Project directory:", settings.projectDir)
print("======================LIST OF VARIABLES IN SETTINGS.PY======================")
config_utilities.print_settings_variables() ## this line prints all variables from settings.py
print("============================================================================")

def yearlypointSourcesbyCatchments():
	"""
	function reads yearly pointsource data rows and assign them to catchments
	"""
	print(f"Preparing yearly point source catchmentIDs in {settings.PS_YEARLY_CATCHMENT_TABLE}")
	engine = settings.pg_engine()
	SQLtxt = 'SELECT * FROM "{0}".{1};'.format(*settings.PS_YEARLY)
	df = PG_helper.readSqlAsTable(SQLtxt,engine)
	df['shape'] = gpnd.points_from_xy(np.array(df['x']), np.array(df['y']))
	catchIDField=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"].lower()
	df[catchIDField]=-1
	gdf = gpnd.GeoDataFrame(df,crs=f"EPSG:{settings.CoordSyst.DefaultProj}",geometry="shape")
	gdf.to_postgis(settings.PS_YEARLY_CATCHMENT_TABLE[1].lower(),
	 			engine,schema=settings.PS_YEARLY_CATCHMENT_TABLE[0],if_exists='replace')
	SQLtxt ="""
	UPDATE {resTBL} SET ({catchIDField}) = (SELECT {catchIDField} FROM
	 ( SELECT p1.{psidField},p2.{catchIDField} 
	 	FROM {resTBL} as p1 LEFT OUTER JOIN {catchTBL} as p2 ON (ST_Within(p1.shape,p2.shape) )
	 	) as jt
	 WHERE {resTBL}.{psidField}=jt.{psidField});
	 """.format(
	 	resTBL=PG_helper.getCompleteTableName(settings.PS_YEARLY_CATCHMENT_TABLE),
	 	catchTBL=PG_helper.getCompleteTableName(settings.CatchmentFile),
	 	psidField=settings.PS_YEARLY_FIELDS["FN_ID"],
	 	catchIDField=catchIDField
	 	)
	PG_helper.executeSQL(SQLtxt,engine)

	# if DataFileName is not None:
	# 	print(f"Delete table {settings.PS_YEARLY}")
	# 	PG_helper.DropTable(settings.PS_YEARLY,engine=engine)
	# engine = None
	# print(f"Preparing yearly point source catchmentIDs in {settings.PS_YEARLY_CATCHMENT_TABLE} OK")


yearlypointSourcesbyCatchments()