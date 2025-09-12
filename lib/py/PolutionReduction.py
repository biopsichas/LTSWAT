# -*- coding: utf-8 -*-

SubBsains = SelectRegion()
Measures=SelectMeasures()
CalculateSubBasins(SubBsains)
WaterBodyStatus=CalculateWaterBodyStatus(SubBsains)

for m in Measures:
    ApplayMeasure(m,SubBsains)
    CalculateSubBasins(SubBsains)
    WaterBodyStatus=CalculateWaterBodyStatus(SubBsains)
