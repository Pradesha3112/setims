import pandas as pd

data = {
    'Teacher_ID': ['T101', 'T102', 'T103', 'T104', 'T105'],
    'Teacher_Name': ['Arun Kumar', 'Meena Devi', 'Rahul Das', 'Kavya S', 'Suresh B'],
    'Teacher_DOB': ['1990-02-10', '1992-06-14', '1988-12-01', '1995-09-23', '1991-04-11'],
    'Home_College': ['Alpha Engineering College', '', 'Beta Arts College', 'Gamma Science College', '']
}

df = pd.DataFrame(data)
df.to_excel('teachers_sample.xlsx', index=False)
print("Created teachers_sample.xlsx")
