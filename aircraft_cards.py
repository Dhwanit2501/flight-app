"""Offline reference catalogue. Dimensions are nominal, not registration-specific.
Sources/variant notes: AIRCRAFT_CARDS.md. None means not yet verified.
"""
# kind: class, engines, nominal length, span/rotor diameter, note
CARDS = {
 'a320': ('JET AIRLINER',2,None,None,'Wingtip configuration varies'),
 'b738': ('JET AIRLINER',2,None,None,'Wingtip configuration varies'),
 'b38m': ('JET AIRLINER',2,None,None,'737 MAX 8 reference'),
 'b789': ('WIDEBODY JET',2,None,None,'787-9 reference'),
 'b744': ('WIDEBODY JET',4,None,None,'747-400 reference'),
 'a388': ('DOUBLE-DECK JET',4,'73 m','~80 m','Full-length double deck'),
 'e175': ('REGIONAL JET',2,'31.68 m','26-28.65 m','Span varies with winglets'),
 'c172': ('PISTON / HIGH WING',1,None,None,'172P reference, not all 172s'),
 'pa28': ('PISTON / LOW WING',1,'7.21 m','10.67 m','Warrior II / fixed landing gear'),
 'r44': ('PISTON HELICOPTER',1,'11.66 m','10.06 m','Length includes rotor envelope'),
 'c550': ('BUSINESS JET',2,None,None,'Citation II / model 550'),
 'dhc6': ('UTILITY TURBOPROP',2,'15.77 m','19.81 m','Series 300 / fixed landing gear'),
}
