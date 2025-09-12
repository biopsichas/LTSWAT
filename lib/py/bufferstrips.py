# -*- coding: utf-8 -*-
"""
Created on Tue Apr 01 15:54:54 2014
buffer strip routines
@author: Juris
"""
import settings
import PG_helper

def prepareBufferStripLayers():
	"""
	procedure intersects layers for bufferzone with the catchment polygons
	-- postgre operations
	-- prepare valid polygon
	CREATE TABLE "Bufferstrips".polygons2 AS
	SELECT ST_Union( ARRAY(SELECT ST_Buffer(shape,0.02) FROM "Bufferstrips".polygons));
	-- Query returned successfully in 5 min 31 secs.
	-- subdivide fo best perfomance (Intersection)
	CREATE TABLE "Bufferstrips".polygons3 AS
	SELECT ST_Subdivide(st_union,500) as shape FROM "Bufferstrips".polygons2;
	CREATE INDEX polygons3_shape_idx ON "Bufferstrips".polygons3 USING GIST (shape);
	-- Query returned successfully in 1 min 12 secs.
	"""
	DataFileName = getattr(settings.BufferZone, 'DataFileName', None)
	if DataFileName is not None:
		print(f"Copy data from {DataFileName} to {settings.BufferZone.TableShapes}")
		PG_helper.copyData2Database(settings.BufferZone.TableShapes[0],settings.BufferZone.TableShapes[1],DataFileName[0],DataFileName[1])
	

	BZ = settings.BufferZone
	print("Intersecting buffer zone polygons {0} with catchment polygons.".format(BZ.TableShapes))
	#Query returned successfully in 43 min 44 secs
	SQLtxt="""DROP TABLE IF EXISTS {resTBL};
	DROP TABLE IF EXISTS {resStatTBL};

	CREATE TABLE {resTBL} AS
	SELECT p1.{CatchID},
		CASE
		WHEN ST_CoveredBy(p2.shape, p1.shape) 
		THEN p2.shape
		ELSE ST_Multi( ST_Intersection(p1.shape, p2.shape)) END AS shape 
	FROM {CatchShapeTBL} AS p1 
		LEFT OUTER JOIN {ShapeTBL} AS p2 
		ON (ST_Intersects(p1.shape, p2.shape) AND NOT ST_Touches(p1.shape, p2.shape) );
	-- Query returned successfully in 50 min.
	ALTER TABLE {resTBL} DROP COLUMN IF EXISTS {area_col};
	ALTER TABLE {resTBL} DROP COLUMN IF EXISTS {len_col};
	ALTER TABLE {resTBL} ADD COLUMN {area_col} double precision;
	ALTER TABLE {resTBL} ADD COLUMN {len_col} double precision;
	UPDATE {resTBL} SET {area_col} = ST_Area(shape);
	UPDATE {resTBL} SET {len_col} = ST_Perimeter(shape);

	CREATE TABLE {resStatTBL} AS
	SELECT {CatchID},ST_Union(t1.shape) as shape FROM {resTBL} t1 GROUP BY {CatchID};
	--Query returned successfully in 2 min 31 secs.
	ALTER TABLE {resStatTBL} DROP COLUMN IF EXISTS {area_col};
	ALTER TABLE {resStatTBL} DROP COLUMN IF EXISTS {len_col};
	ALTER TABLE {resStatTBL} ADD COLUMN {area_col} double precision;
	ALTER TABLE {resStatTBL} ADD COLUMN {len_col} double precision;
	UPDATE {resStatTBL} SET {area_col} = ST_Area(shape);
	UPDATE {resStatTBL} SET {len_col} = ST_Perimeter(shape);
	-- SELECT {CatchID}, sum({area_col}) as {area_col},sum({len_col}) as {len_col} FROM {resTBL} GROUP BY {CatchID};
	""".format(
			resTBL = '"{0}".{1}'.format(BZ.Table_BY_CATCHMENTS[0],BZ.Table_BY_CATCHMENTS[1]),
			resStatTBL = '"{0}".{1}'.format(BZ.Table_STAT_BY_CATCHMENTS[0],BZ.Table_STAT_BY_CATCHMENTS[1]),
			ShapeTBL='"{0}".{1}'.format(BZ.TableShapes[0],BZ.TableShapes[1]),
			CatchShapeTBL = '"{0}".{1}'.format(settings.CatchmentFile[0],settings.CatchmentFile[1]),
			CatchID = settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"],
			area_col= BZ.FN_area,
			len_col= BZ.FN_length
	)
	PG_helper.executeSQL(SQLtxt)

	if DataFileName is not None:
		print(f"Delete table {settings.BufferZone.TableShapes}")
		PG_helper.DropTable(settings.BufferZone.TableShapes[0],settings.BufferZone.TableShapes[1])
	print("Intersecting buffer zone tableas are ready.")

def readBufferStrips(self,bufferzonetable): 
	"""
	 read buffer strip data from bufferzonetable and assign to self.catchments (self is of type catchments.TProject)
	 this is the method of catchments.TProject	
	"""
	print("Reading buffer strip widths from {0}".format(bufferzonetable))
	engine = settings.pg_engine()
	fcatch_s=settings.WatershedDefinitionVars["FIELDNAME_CATCHMENTID_C"]
	BZ = settings.BufferZone
	sqltxt = """SELECT {fields} FROM {TBL}""".format(
		TBL = '"{0}".{1}'.format(bufferzonetable[0],bufferzonetable[1]),#settings.AtmDep.Table_BY_CATCHMENTS[0],settings.AtmDep.Table_BY_CATCHMENTS[1]),
		fields=",".join([fcatch_s, BZ.FN_area,BZ.FN_length])
		)
	with engine.connect() as con:
		rs = con.execute(sqltxt)
		for row in rs:
			cid,area,perimeter = row
			if cid in iter(self.catchments.keys()):
				if (area is not None) and (perimeter is not None) and (perimeter>0.0):
					## approximate value of width of the long polygon 
					self.catchments[cid].bufferstripwidth = 2 * area / perimeter 
				else:	
					self.catchments[cid].bufferstripwidth = 0.0
				if (area is not None) and (area > 0.0):
					self.catchments[cid].filter_ratio = self.catchments[cid].area / area
	print("Readed buffer strip widths from {0}".format(bufferzonetable))


