"""Local, formula-free Excel export of investigation cards and citations."""
import base64, io, re, zipfile
from xml.sax.saxutils import escape
from xml.etree.ElementTree import fromstring

def verify(payload,expected):
    """Reopen the actual archive and read every cell back before offering it to the UI."""
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        if z.testzip() is not None:raise ValueError('工作簿文件未通过校验')
        for name in ('[Content_Types].xml','_rels/.rels','xl/_rels/workbook.xml.rels','xl/workbook.xml'):
            fromstring(z.read(name))
        sheet=fromstring(z.read('xl/worksheets/sheet1.xml'))
    if sheet.find('.//{*}f') is not None:raise ValueError('工作簿包含意外公式')
    rows=[[cell.findtext('{*}is/{*}t','') for cell in row] for row in sheet.findall('{*}sheetData/{*}row')]
    if rows!=expected:raise ValueError('工作簿内容与所选记录不一致')
    return len(rows)


def export(rows):
    if not isinstance(rows,list) or not rows or len(rows)>20000:raise ValueError('请导出 1 到 20000 行内容')
    table=[];expected=[]
    for i,row in enumerate(rows,1):
        if not isinstance(row,list) or len(row)>256:raise ValueError('表格列数无效')
        cells=[];expected.append([])
        for value in row:
            text=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]','',str('' if value is None else value)).replace('\r\n','\n').replace('\r','\n')
            if len(text.encode('utf-16-le'))>65534:raise ValueError('单元格超出 Excel 字数限制，请缩短内容')
            expected[-1].append(text)
            cells.append('<c t="inlineStr"><is><t xml:space="preserve">'+escape(text)+'</t></is></c>')
        table.append(f'<row r="{i}">'+''.join(cells)+'</row>')
    out=io.BytesIO()
    ns="http://schemas.openxmlformats.org"
    rel=ns+'/officeDocument/2006/relationships'
    def link(kind,to):
        return f'<Relationships xmlns="{ns}/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/{kind}" Target="{to}"/></Relationships>'
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',f'<Types xmlns="{ns}/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        z.writestr('_rels/.rels',link('officeDocument','xl/workbook.xml'))
        z.writestr('xl/_rels/workbook.xml.rels',link('worksheet','worksheets/sheet1.xml'))
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{ns}/spreadsheetml/2006/main" xmlns:r="{rel}"><sheets><sheet name="调查与出处" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{ns}/spreadsheetml/2006/main"><cols><col min="1" max="1" width="26" customWidth="1"/><col min="2" max="256" width="48" customWidth="1"/></cols><sheetData>'+''.join(table)+'</sheetData></worksheet>')
    payload=out.getvalue()
    return {'file':base64.b64encode(payload).decode('ascii'),'verifiedRows':verify(payload,expected)}
