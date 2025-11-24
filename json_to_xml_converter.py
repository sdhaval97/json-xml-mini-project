import json
import re
import xml.etree.ElementTree as ET
from xml.dom import minidom
from datetime import datetime, timezone

def parse_odata_date(date_str):
    """
    Converts SAP OData date format /Date(1754006400000)/ to ISO string.
    """
    if not isinstance(date_str, str):
        return ""
    
    # Extract digits from the string
    match = re.search(r'(\d+)', date_str)
    if match:
        timestamp = int(match.group(1))
        # OData timestamps are in milliseconds, convert to seconds
        dt = datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc)
        return dt.strftime('%Y-%m-%dT%H:%M:%S')
    return ""

def get_val(data, keys, default=""):
    """
    Safely navigates nested dictionaries.
    keys: list of strings representing the path e.g. ['userNav', 'email']
    """
    current = data
    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        elif isinstance(current, list) and len(current) > 0 and isinstance(key, int):
             # Handle list indices if necessary
            current = current[key]
        else:
            return default
            
    # Handle None or non-string types for XML compatibility
    if current is None:
        return default
    if isinstance(current, bool):
        return str(current).lower()
    return str(current)

def convert_json_to_xml(input_file_path):
    """
    Reads JSON from input_path and writes XML to a generated output path.
    """
    
    # 1. Load the JSON Data
    try:
        with open(input_file_path, 'r', encoding='utf-8') as f:
            # We use ast.literal_eval if the file contains Python-style dicts (None, False, ')
            # Otherwise we use standard json.load
            content = f.read()
            try:
                data = json.loads(content)
            except json.JSONDecodeError:
                # Fallback for Python-dictionary style strings (single quotes, None, False)
                import ast
                data = ast.literal_eval(content)
    except Exception as e:
        return f"Error reading file: {str(e)}"

    # 2. Create XML Root
    root = ET.Element("EmpJob")
    
    results = data.get('d', {}).get('results', [])

    for record in results:
        emp_job = ET.SubElement(root, "EmpJob")

        # --- MAPPING LOGIC START ---
        # We map XML tags to specific JSON paths here
        
        # Basic User Info
        ET.SubElement(emp_job, "Global_ID").text = get_val(record, ['userId'])
        ET.SubElement(emp_job, "Users_Sys_Id").text = get_val(record, ['userId'])
        ET.SubElement(emp_job, "Email").text = get_val(record, ['userNav', 'email'])
        ET.SubElement(emp_job, "isContingentWorker").text = get_val(record, ['employmentNav', 'isContingentWorker'])
        ET.SubElement(emp_job, "username").text = get_val(record, ['userNav', 'username'])
        
        # Location & Country (Deep nested access)
        # Accessing: userNav -> empInfo -> personNav -> homeAddressNavDEFLT -> results[0] -> country
        addr_results = get_val(record, ['userNav', 'empInfo', 'personNav', 'homeAddressNavDEFLT', 'results'])
        country_val = addr_results[0].get('country', '') if isinstance(addr_results, list) and addr_results else ''
        ET.SubElement(emp_job, "country").text = country_val

        # Legal Entity
        ET.SubElement(emp_job, "legal_entity_id").text = get_val(record, ['company'])
        ET.SubElement(emp_job, "legal_entity_name").text = get_val(record, ['companyNav', 'name_defaultValue'])
        
        # Finance
        ET.SubElement(emp_job, "currency").text = get_val(record, ['costCenterNav', 'cust_CurrencyKey'])
        ET.SubElement(emp_job, "costcenter_code").text = get_val(record, ['costCenter'])
        ET.SubElement(emp_job, "profitcenter_code").text = get_val(record, ['costCenterNav', 'cust_ProfitCenter'])

        # Location
        ET.SubElement(emp_job, "location_id").text = get_val(record, ['location'])
        ET.SubElement(emp_job, "location_name").text = get_val(record, ['locationNav', 'name'])
        ET.SubElement(emp_job, "contract_location").text = get_val(record, ['location']) # Assuming same as location

        # Org Units
        ET.SubElement(emp_job, "organization_unit_code").text = get_val(record, ['division'])
        ET.SubElement(emp_job, "organization_unit_name").text = get_val(record, ['divisionNav', 'name_defaultValue'])
        
        # Department (Using customString17 as seen in your JSON logic)
        ET.SubElement(emp_job, "department_code").text = get_val(record, ['customString17'])
        ET.SubElement(emp_job, "department_name").text = get_val(record, ['customString17Nav', 'externalName_defaultValue'])
        
        # Business Unit
        ET.SubElement(emp_job, "business_unit_code").text = get_val(record, ['businessUnit'])
        ET.SubElement(emp_job, "business_unit_name").text = get_val(record, ['businessUnitNav', 'name_defaultValue'])
        
        # OpCo (Mapped to Division based on typical SF setups, verify if needed)
        ET.SubElement(emp_job, "opco_code").text = get_val(record, ['division']) 
        ET.SubElement(emp_job, "opco_name").text = get_val(record, ['divisionNav', 'name_defaultValue'])

        # Job Details
        ET.SubElement(emp_job, "jobcode").text = get_val(record, ['jobCode'])
        ET.SubElement(emp_job, "global_job_title").text = get_val(record, ['jobCodeNav', 'name_defaultValue'])
        ET.SubElement(emp_job, "Job_Title").text = get_val(record, ['jobCodeNav', 'name_defaultValue'])
        
        # Job Family
        ET.SubElement(emp_job, "JF_Family").text = get_val(record, ['jobCodeNav', 'cust_JFFamilyNav', 'cust_Description_defaultValue'])

        # Miscellaneous
        ET.SubElement(emp_job, "email_account_type").text = get_val(record, ['customString4Nav', 'localeLabel'])
        ET.SubElement(emp_job, "employee_type").text = get_val(record, ['employeeType'])
        ET.SubElement(emp_job, "employee_status").text = get_val(record, ['emplStatus'])
        ET.SubElement(emp_job, "parent_position").text = get_val(record, ['positionNav', 'parentPosition', 'code'])
        
        # Dates
        raw_date = get_val(record, ['lastModifiedOn'])
        ET.SubElement(emp_job, "last_updated_time_in_horizon").text = parse_odata_date(raw_date)

        # Empty/Placeholder fields (Data not present in input source but required in XML schema)
        fields_not_in_json = [
            "job_role", "job_role_description", "functional_discipline", 
            "functional_discipline_name", "job_area_code", "job_area_name", "jobcode_code"
        ]
        for field in fields_not_in_json:
            ET.SubElement(emp_job, field).text = ""

        # --- MAPPING LOGIC END ---

    # 3. Generate Output Filename
    output_file_path = input_file_path.rsplit('.', 1)[0] + '_converted.xml'

    # 4. Save Pretty-Printed XML
    xml_str = minidom.parseString(ET.tostring(root)).toprettyxml(indent="   ")
    
    with open(output_file_path, "w", encoding="utf-8") as f:
        f.write(xml_str)

    return output_file_path

# --- Execution Block ---
if __name__ == "__main__":
    # You can define the input path here
    input_path = "data.json" 
    
    import os
    if not os.path.exists(input_path):
        print("Please ensure your JSON file exists at the path.")
    else:
        result_path = convert_json_to_xml(input_path)
        print(f"Conversion complete. Output file: {result_path}")