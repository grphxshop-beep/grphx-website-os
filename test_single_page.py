import re

with open("generate_statement.py") as f:
    code = f.read()

# Make margins tighter and table padding smaller
code = code.replace("topMargin=40,", "topMargin=28,")
code = code.replace("bottomMargin=45", "bottomMargin=28")
code = code.replace("Spacer(1, 10)", "Spacer(1, 6)")
code = code.replace("Spacer(1, 12)", "Spacer(1, 6)")
code = code.replace("('TOPPADDING', (0,0), (-1,-1), 3.5),", "('TOPPADDING', (0,0), (-1,-1), 2.2),")
code = code.replace("('BOTTOMPADDING', (0,0), (-1,-1), 3.5),", "('BOTTOMPADDING', (0,0), (-1,-1), 2.2),")
code = code.replace("('TOPPADDING', (0,0), (-1,-1), 4),", "('TOPPADDING', (0,0), (-1,-1), 2.5),")
code = code.replace("('BOTTOMPADDING', (0,0), (-1,-1), 4),", "('BOTTOMPADDING', (0,0), (-1,-1), 2.5),")

with open("generate_statement.py", "w") as f:
    f.write(code)

