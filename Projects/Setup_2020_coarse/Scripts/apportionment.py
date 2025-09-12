import sys
import settings
import catchments
import config
import retention

import case_select
#settings.PGDBhost = settings.DebugingOptions.PGDBhost

output_file =settings.projectDir+'/GIS/apportionment/'+ f'apportionment_{settings.defaultCaseSubDir}.xlsx'
output_file_detailed =settings.projectDir+'/GIS/apportionment/'+ f'apportionment_detailed_{settings.defaultCaseSubDir}.xlsx'

mayReadFromPickle = False
project=catchments.TProject.readProject(mayReadFromPickle, settings.projectPickleFile, watershednamelist=[])
watershednamelist = []
#watershednamelist = ['BalticSea/AkmenaDane','BalticSea/Sventoji','BalticSea/Block1','BalticSea/KlaipedaChannel','BalticSea/Smeltale',
#                     'Bartuva/Apse','Bartuva/Bartuva','Dauguva/Birveta','Dauguva/Dysna','Dauguva/Druksa','Dauguva/Laukesa','Dauguva/Rauda',
#                     'Dauguva/Stelmuze','Dubysa/Dubysa','Jura/Ezeruona','Jura/Jura','Jura/Sesuvis','LielupeMI/Block1','LielupeMI/Block2',
#                     'LielupeMI/Block3','LielupeMI/Svete','Merkys/Merkys','Merkys/Merkys_upstr','Merkys/Pelesa','Merkys/Salcia','Merkys/Varene',
#                     'Merkys/Verseka','Minija/Minija_dwnstr','Minija/Minija_midstr','Minija/Minija_upstr','Minija/Veivirzas','Minija/Zvelsa',
#                     'Musa/Daugyvene','Musa/Kruoja','Musa/Kulpe','Musa/Levuo_dwnstr','Musa/Levuo_upstr','Musa/Mazupe','Musa/Musa_dwnstr',
#                     'Musa/Musa_Upstr','Musa/Pyvesa','Musa/Tatula','Nemunas/Atmata','Nemunas/BaltojiAncia','Nemunas/Gauja','Nemunas/Gege',
#                     'Nemunas/Jiesia','Nemunas/JuodojiAncia','Nemunas/Mituva','Nemunas/Nemunas_dwnstr','Nemunas/Nemunas_midstr','Nemunas/Nemunas_upstr',
#                     'Nemunas/Pakalne','Nemunas/Perseke','Nemunas/Sysa','Nemunas/Skirvyte','Nemunas/Streva','Nemunas/Verkne','Nemunelis/Apascia',
#                     'Nemunelis/Nemunelis_dwnstr','Nemunelis/Nemunelis_upstr','Neris/Lomena','Neris/Muse','Neris/Neris_dwnstr','Neris/Neris_upstr',
#                     'Neris/Vilnia','Neris/Voke','Nevezis/Aluona','Nevezis/Barupe','Nevezis/Kirsinas','Nevezis/Nevezis_dwnstr','Nevezis/Nevezis_midstr',
#                     'Nevezis/Nevezis_upstr','Nevezis/Obelis','Nevezis/Smilga','Nevezis/Susve','Prieglius/Prieglius','Sesupe/Jotija','Sesupe/Nova',
#                     'Sesupe/Pilve','Sesupe/Sesupe_dwnstr','Sesupe/Sesupe_upstr','Sesupe/Sirvinta','Sesupe/Visakis','Shventoji/Jara','Shventoji/Shventoji_A',
#                     'Shventoji/Shventoji_dwnstr','Shventoji/Shventoji_midstr','Shventoji/Siesartis','Shventoji/Sirvinta','Shventoji/Virinta','Shventoji/Vyzuona',
#                     'Venta/Block1','Venta/Dabikine','Venta/Uogys','Venta/Vadakstis','Venta/Varduva','Venta/Venta_dwnstr','Venta/Venta_upstr','Venta/Virvycia',
#                     'Zeimena/Dubinga','Zeimena/Kiauna','Zeimena/Lakaja','Zeimena/Zeimena','Zeimena/Zeimena_upstr']

startyear, endyear = 2023, 2023

output, groupedOutput = retention.CalculateApportionment(project, watershednamelist,  startyear=startyear, endyear=endyear, )

groupedOutput.OutputXls(output_file)
output.OutputXls(output_file_detailed)
