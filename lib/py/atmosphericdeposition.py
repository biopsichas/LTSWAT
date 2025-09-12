# -*- coding: utf-8 -*-
"""
Created on Fri Mar 28 17:03:04 2014
atmospheric deposition routines
@author: Juris
"""
import settings
import PG_helper

def prepareAtmosphericDepositionLayers():
	"""
	 function intersects catchments layer with atmospheric deposition polygons
	 and prepares precipitation, NO3dry, NO3wet, NH4dry and NH4wet data for each intersected polygon
	"""
	DataFileName = getattr(settings.AtmDep, 'DataFileName', None)
	if DataFileName is not None:
		print(f"Copy data from {DataFileName} to {settings.AtmDep.TableShapes}")
		PG_helper.copyData2Database(settings.AtmDep.TableShapes[0],settings.AtmDep.TableShapes[1],DataFileName[0])
	print("Preparing  atmospheric deposition polygons in {0}".format(settings.AtmDep.TableShapes))
	SQLtxt="""DROP TABLE IF EXISTS {resTBL};
	CREATE TABLE {resTBL} AS
	SELECT p1.{CatchID}, p2.no3_dry,p2.no3_wet,p2.nh4_dry,p2.nh4_wet,p2.precipitation,
		CASE
		WHEN ST_CoveredBy(p1.shape, p2.shape) 
		THEN p1.shape
		ELSE ST_Multi( ST_Intersection(p1.shape, p2.shape)) END AS shape 
	FROM {CatchShapeTBL} AS p1 
		LEFT OUTER JOIN {AtmDepShapeTBL} AS p2 
		ON (ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape) );
	ALTER TABLE {resTBL} DROP COLUMN IF EXISTS {area_col};
	ALTER TABLE {resTBL} ADD COLUMN {area_col} double precision;
	UPDATE {resTBL} SET {area_col} = ST_Area(shape);
	""".format(
			resTBL = '"{0}".{1}'.format(settings.AtmDep.Table_BY_CATCHMENTS[0],settings.AtmDep.Table_BY_CATCHMENTS[1]),
			AtmDepShapeTBL='"{0}".{1}'.format(settings.AtmDep.TableShapes[0],settings.AtmDep.TableShapes[1]),
			CatchShapeTBL = '"{0}".{1}'.format(settings.CatchmentFile[0],settings.CatchmentFile[1]),
			CatchID = settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
			area_col= settings.AtmDep.FN_area
	)
	PG_helper.executeSQL(SQLtxt)
	print("Atmospheric deposition table is ready")

def readAtmosphericDeposition(self,depositionByCatchments): 
	"""
	 read atmospheric deposition data from depositionByCatchments and assign to self.catchments (self is of type catchments.TProject)
	 this is the method of catchments.TProject	
	"""
	print("Reading atmospheric deposition data from {0}".format(depositionByCatchments))
	engine = settings.pg_engine()
	fcatch_s=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
	sqltxt = """SELECT  {fields} FROM {TBL}""".format(
		TBL = PG_helper.getCompleteTableName(settings.AtmDep.Table_BY_CATCHMENTS),
		fields=",".join([fcatch_s, settings.AtmDep.FN_NH4_dry,
			settings.AtmDep.FN_NH4_wet,settings.AtmDep.FN_NO3_dry,
			settings.AtmDep.FN_NO3_wet,settings.AtmDep.FN_precip,
			settings.AtmDep.FN_area])
		)
	with engine.connect() as con:
		rs = con.execute(sqltxt)
		for c in self.catchments.values():
			c.atmosphericdeposition=[0.0,0.0,0.0,0.0,0.0,0.0]
		for row in rs:
			cid,NH4_dry,NH4_wet,NO3_dry,NO3_wet,prec,a = row
			#a = 0
			if cid in self.catchments:
				#NH4_dry=row._mapping(settings.AtmDep.FN_NH4_dry)
				#NH4_wet=row._mapping(settings.AtmDep.FN_NH4_wet)
				#NO3_dry=row._mapping(settings.AtmDep.FN_NO3_dry)
				#NO3_wet=row._mapping(settings.AtmDep.FN_NO3_wet)
				#prec=row._mapping(settings.AtmDep.FN_precip)
				#a=row._mapping(settings.AtmDep.FN_area)
				c=self.catchments[cid]
				## summing atmospheric deposition values weighted by polygon area
				c.atmosphericdeposition[0]+=NH4_wet*a  
				c.atmosphericdeposition[1]+=NO3_wet*a
				c.atmosphericdeposition[2]+=NH4_dry*a
				c.atmosphericdeposition[3]+=NO3_dry*a
				c.atmosphericdeposition[4]+=prec*a
				c.atmosphericdeposition[5]+=1.0*a ## sum total amount of polygon area per catchment (coul be in principle different from catchment area, if atdep file does not cover whole territory)
		for c in self.catchments.values():
			if c.atmosphericdeposition[5]>0:
				for i in range(5):
					c.atmosphericdeposition[i]/=c.atmosphericdeposition[5] ## normalizing by total area
				## calculate concentrations of wet deposition 1 mgN/m^2/mm=1 mg/l!!
				if c.atmosphericdeposition[4]>0:	
					c.atmosphericdeposition[0]/=c.atmosphericdeposition[4]
					c.atmosphericdeposition[1]/=c.atmosphericdeposition[4]
				## change units of dry deposition 1 mg/m^2/year = 0.01 kg/ha/year	
				c.atmosphericdeposition[2]*=0.01
				c.atmosphericdeposition[3]*=0.01
			else:		
				for i in range(5):
					c.atmosphericdeposition[i]=0.0
	engine=None
	
