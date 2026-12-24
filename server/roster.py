"""Excel roster exchange for the local organizer."""
from io import BytesIO
from zipfile import ZipFile
from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font,PatternFill,Alignment


class RosterError(ValueError):
    pass


def next_id(c, table):
    # Keep old ballots and admin pages from referencing a newly created record.
    if table not in ("teams", "people"):
        raise ValueError
    c.execute("insert or ignore into id_history(kind,last) values(?,0)",(table,))
    c.execute(f"update id_history set last=max(last,coalesce((select max(id) from {table}),0))+1 where kind=?",(table,))
    return c.execute("select last from id_history where kind=?",(table,)).fetchone()[0]


def template_file():
    book=Workbook()
    sheet=book.active
    sheet.title="参会名单"
    sheet.append(["部门","姓名"])
    sheet.freeze_panes="A2"
    sheet.row_dimensions[1].height=30
    sheet.sheet_format.defaultRowHeight=21
    for cell in sheet[1]:
        sheet.column_dimensions[cell.column_letter].width=30
        cell.font=Font(name="微软雅黑",bold=True,color="FFFFFF",size=12)
        cell.fill=PatternFill("solid",fgColor="981F38")
        cell.alignment=Alignment(horizontal="left",vertical="center",indent=1)
    output=BytesIO()
    book.save(output)
    output.seek(0)
    return output


def read_people(file):
    if not file or not file.filename.lower().endswith(".xlsx"):
        raise RosterError("请选择 .xlsx 文件。")
    try:
        stream=BytesIO(file.read())
        with ZipFile(stream) as archive:
            if sum(item.file_size for item in archive.infolist())>32*1024**2:
                raise RosterError("工作簿过大，请将名单单独保存为新文件。")
        stream.seek(0)
        book=load_workbook(stream,read_only=True,keep_links=False)
        try:
            sheet=book.worksheets[0]
            sheet.reset_dimensions()
            lines=sheet.iter_rows(max_col=100,values_only=True)
            header=[str(v).strip() for v in next(lines,())]
            def column(names):
                matches=[i for i,v in enumerate(header) if v in names]
                if len(matches)!=1:
                    raise RosterError("请在首张工作表第一行设置「部门」和「姓名」两列，各出现一次。")
                return matches[0]
            group=column(("部门","小组","部门名称","所属部门","小组名称","组别"))
            person=column(("姓名","成员姓名","名字","成员","员工姓名"))
            result=[]
            for line,row in enumerate(lines,2):
                if line>10001:
                    raise RosterError("单次最多读取 10000 行，请分批导入。")
                pair=tuple(str(row[i]).strip() if row[i] is not None else "" for i in (group,person))
                if not any(pair): continue
                if any(not x or len(x)>40 or x.startswith("=") for x in pair):
                    raise RosterError(f"第 {line} 行有误，请填写部门和姓名，各限 40 字，公式请粘贴为值。")
                result.append(pair)
            if not result: raise RosterError("表格中没有成员，请从第二行开始填写。")
            return result
        finally:
            book.close()
    except RosterError:
        raise
    except Exception as exc:
        raise RosterError("无法读取，请另存为未加密的 .xlsx 文件。") from exc


def import_people(connection,file):
    pairs=read_people(file)
    with connection as c:
        c.execute("begin immediate")
        teams=dict(c.execute("select name,id from teams"))
        existing=set(map(tuple,c.execute("select team,name from people")))
        before=len(teams)
        added=0
        for team,name in pairs:
            if team not in teams:
                teams[team]=c.execute("insert into teams(id,name) values(?,?)",(next_id(c,"teams"),team)).lastrowid
            key=(teams[team],name)
            if key in existing: continue
            c.execute("insert into people(id,team,name) values(?,?,?)",(next_id(c,"people"),*key))
            existing.add(key)
            added+=1
    return f"导入完成。新增 {len(teams)-before} 个部门、{added} 名成员，跳过 {len(pairs)-added} 条重复记录。"
