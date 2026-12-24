import fs from 'node:fs/promises';
import {Workbook,SpreadsheetFile,FileBlob} from '@oai/artifact-tool';
import {readFileSync} from 'node:fs';
const data=JSON.parse(readFileSync(0,'utf8'));
const review=process.argv.includes('--review');
const wb=Workbook.create({defaultFont:'Helvetica Neue'});
const names=['Dashboard','Monthly','Clients','Invoices','Receipts','Entries','Bank','Founders','Settings','START.HERE'];
const [dash,monthly,clients,inv,receipts,entries,bank,founders,settings,guide]=names.map(n=>wb.worksheets.add(n));
const font='Helvetica Neue',ink='#112544',blue='#1D4ED8',green='#08724A',pale='#F1F5FB';
const money='"₹"#,##0.00;("₹"#,##0.00);"-"',date='dd mmm yyyy',pct='0.0%';
const length=Math.max(100,...names.map(n=>(data[n]?.length||0)+25)),last=length+6;
const cell=(s,a)=>s.getRange(a);
const value=(s,a,v)=>cell(s,a).values=[[v]];
const form=(s,a,f)=>cell(s,a).formulas=[['='+f]];
const col=i=>String.fromCharCode(66+i);
const rng=(s,c)=>s+'!$'+c+'$7:$'+c+'$'+last;
const bad={fill:'#FFE5DF',font:{bold:true,color:'#A22617'}};
function start(s,title,widths,rows=25){
  const end=col(widths.length-1);
  s.showGridLines=false;
  const area=cell(s,'A1:'+end+rows);
  area.format.font={name:font,size:10,color:ink};
  area.format.rowHeight=19;area.format.verticalAlignment='center';
  cell(s,'A1').format.columnWidth=2;
  widths.forEach((w,i)=>cell(s,col(i)+'1').format.columnWidth=w);
  value(s,'B2',title);value(s,'B3',s.name);
  cell(s,'B2').format.font={name:font,size:14,bold:true,color:ink};
  cell(s,'B2:'+end+'2').format.borders={bottom:{style:'thin',color:'#BDCCDF'}};
  cell(s,'B2').format.rowHeight=26;
  cell(s,'B3').format.font.color=blue;
}
function header(s,n,labels){
  const h=cell(s,'B'+n+':'+col(labels.length-1)+n);
  h.values=[labels];h.format.fill=pale;h.format.font.bold=true;
  h.format.horizontalAlignment='center';h.format.wrapText=true;h.format.rowHeight=31;
  value(s,'A'+n,'x');cell(s,'A'+n).format.font.color='#D7DFEA';
}
function fmt(s,a,code){
  const r=cell(s,a);r.setNumberFormat(code);r.format.horizontalAlignment='right';
}
function input(s,a){
  cell(s,a).format.fill='#FFF6D9';cell(s,a).format.font.color=blue;
}
function list(s,c,values){
  cell(s,c+'7:'+c+last).dataValidation={rule:{type:'list',values}};
}
function table(s,title,labels,widths,n,dates,amounts,hint){
  start(s,title,widths,last);value(s,'B5',hint);
  header(s,6,labels);
  const rows=data[s.name].map(row=>row.map(v=>typeof v==='string'&&/^[=+@-]/.test(v)?"'"+v:v));
  if(rows.length)s.getRangeByIndexes(6,1,rows.length,n).values=rows;
  const t=s.tables.add('B6:'+col(labels.length-1)+last,true,s.name+'Data');
  t.showFilterButton=true;t.style='TableStyleLight1';
  input(s,'B7:'+col(n-1)+last);
  for(const c of dates)fmt(s,c+'7:'+c+last,date);
  for(const c of amounts)fmt(s,c+'7:'+c+last,money);
  s.freezePanes.freezeRows(6);
}
function calc(s,c,fn){
  const r=cell(s,c+'7:'+c+last);
  r.formulas=Array.from({length},(_,i)=>['=IF(B'+(7+i)+'="","",'+fn(7+i)+')']);
  r.format.font.color=fn(7).includes('!')?green:'#000000';
}
start(settings,'Halcan Tech Media financial settings',[32,22,24,24,23]);
header(settings,6,['Policy','Value','Source']);
[['Report month',data.month,'Portal selection'],['Advance',0.7,'Standard terms'],['Balance due after (days)',15,'Standard terms'],['Commission per conversion',data.commission,'Halcan policy'],['Reserve share',data.reserve,'Halcan policy']].forEach((row,i)=>settings.getRangeByIndexes(i+6,1,1,3).values=[row]);
input(settings,'C7:C11');fmt(settings,'C7','mmm yyyy');fmt(settings,'C8',pct);fmt(settings,'C10',money);fmt(settings,'C11',pct);
header(settings,14,['Standard plan calculator','Gross invoice','Start','Advance due','Balance due']);
value(settings,'B15','Enter gross and start date');input(settings,'C15:D15');fmt(settings,'C15',money);fmt(settings,'D15',date);
form(settings,'E15','IF(COUNT(C15,C8)<2,"",ROUND(C15*C8,2))');
form(settings,'F15','IF(E15="","",C15-E15)');fmt(settings,'E15:F15',money);
value(settings,'B16','Balance due date');form(settings,'C16','IF(COUNT(D15,C9)<2,"",D15+C9)');fmt(settings,'C16',date);
value(settings,'B18','Eligible conversions');input(settings,'C18');value(settings,'B19','Expected commission');form(settings,'C19','IF(COUNT(C18,C10)<2,"",C18*C10)');fmt(settings,'C19',money);
table(clients,'Client balances in INR',['Client ID','Client name','Invoiced','Verified paid','Outstanding','Overdue'],[17,35,21,21,21,21],2,'','DEFG','Use a unique client ID. Invoices link to the ID, even if a name changes.');
table(inv,'Service invoices and due dates',['Invoice ID','Client ID','Issued','Instalment','Due','Gross','Output GST','Net service','Verified paid','Outstanding','Status','Overdue'],[17,16,19,24,19,20,19,20,20,21,19,20],7,'DF','GHIJKM','Use one row per instalment. Enter the GST amount included in gross, including zero if applicable.');
table(receipts,'Client receipts',['Book ID','Invoice ID','Received','Reference','Amount','State','Cash in','Bank status'],[18,17,19,30,20,19,21,21],6,'D','FH','Use a unique P-prefixed book ID. Only verified payments affect balances.');
table(entries,'Operating costs, funding and reserves',['Book ID','Record date','Type','Payee or founder','Reference','Gross','Input credit','Status','Paid date','Client ID','Category','Renewal','Notes','Net cost','Cash flow','Bank status','Renewal alert'],[17,19,20,29,24,19,19,17,19,16,22,19,32,19,19,20,20],13,'CJM','GHOP','Use E-prefixed IDs. Enter positive amounts. Record actual paid dates for cash transactions.');
table(bank,'Bank statement matching',['Statement date','Reference','Signed amount','Book ID','Book amount','Difference','Status'],[21,27,21,19,20,20,22],4,'B','DFG','Enter debits as negatives. Match each book ID only once.');
list(inv,'E',['Advance','Balance','Other']);list(receipts,'G',['Pending','Verified','Rejected']);
list(entries,'D',['opening','capital','loan','repayment','expense','subscription','payroll','commission','gst','reserve','release']);
list(entries,'I',['Pending','Approved','Rejected']);
calc(receipts,'H',r=>'IF(G'+r+'="Verified",F'+r+',0)');
calc(inv,'I',r=>'G'+r+'-H'+r);
calc(inv,'J',r=>'SUMIF('+rng('Receipts','C')+',B'+r+','+rng('Receipts','H')+')');
calc(inv,'K',r=>'MAX(0,G'+r+'-J'+r+')');
calc(inv,'L',r=>'IF(OR(COUNT(D'+r+',F'+r+',G'+r+',H'+r+')<4,COUNTIF('+rng('Clients','B')+',C'+r+')<>1,COUNTIF($B$7:$B$'+last+',B'+r+')<>1),"Review",IF(J'+r+'>G'+r+',"Overpaid",IF(K'+r+'=0,"Paid",IF(F'+r+'<TODAY(),"Overdue","Open"))))');
calc(inv,'M',r=>'IF(L'+r+'="Overdue",K'+r+',0)');
cell(inv,'L7:L'+last).conditionalFormats.addCustom('=OR(L7="Overdue",L7="Review",L7="Overpaid")',bad);
for(const [c,a] of Object.entries({D:'G',E:'J',F:'K',G:'M'}))
  calc(clients,c,r=>'SUMIF('+rng('Invoices','C')+',B'+r+','+rng('Invoices',a)+')');
calc(entries,'O',r=>'IF(AND(I'+r+'="Approved",OR('+['expense','subscription','payroll','commission'].map(k=>'D'+r+'="'+k+'"').join(',')+')),G'+r+'-H'+r+',0)');
calc(entries,'P',r=>'IF(OR(I'+r+'<>"Approved",J'+r+'="",D'+r+'="opening",D'+r+'="reserve",D'+r+'="release"),0,IF(OR(D'+r+'="capital",D'+r+'="loan"),G'+r+',-G'+r+'))');
calc(entries,'R',r=>'IF(M'+r+'="","",IF(M'+r+'<TODAY(),"Overdue",IF(M'+r+'<=TODAY()+7,"Due soon","Upcoming")))');
cell(entries,'R7:R'+last).conditionalFormats.addCustom('=OR(R7="Due soon",R7="Overdue")',bad);
for(const [s,c,a] of [[entries,'Q','P'],[receipts,'I','H']])
  calc(s,c,r=>'IF('+a+r+'=0,"",IF(COUNTIF('+rng('Bank','E')+',B'+r+')=0,"Unmatched","Linked"))');
calc(bank,'F',r=>'IF(E'+r+'="","",SUMIF('+rng('Receipts','B')+',E'+r+','+rng('Receipts','H')+')+SUMIF('+rng('Entries','B')+',E'+r+','+rng('Entries','P')+'))');
calc(bank,'G',r=>'IF(E'+r+'="","",ROUND(D'+r+'-F'+r+',2))');
calc(bank,'H',r=>'IF(E'+r+'="","Unmatched",IF(COUNTIF($E$7:$E$'+last+',E'+r+')>1,"Duplicate",IF(OR(G'+r+'<>0,F'+r+'=0),"Review","Matched")))');
cell(bank,'H7:H'+last).conditionalFormats.addCustom('=AND(B7<>"",H7<>"Matched")',bad);
start(founders,'Founder capital and loans in INR',[22,19,20,20,20,22]);
header(founders,6,['Founder','Ownership','Capital','Loans in','Repaid','Loan balance']);
data.founders.forEach(([name,share],i)=>{
  const r=i+7;value(founders,'B'+r,name);value(founders,'C'+r,share/100);
  ['capital','loan','repayment'].forEach((kind,j)=>form(founders,col(j+2)+r,'SUMIFS('+rng('Entries','G')+','+rng('Entries','D')+',"'+kind+'",'+rng('Entries','E')+',$B'+r+','+rng('Entries','I')+',"Approved")'));
  form(founders,'G'+r,'E'+r+'-F'+r);
});
input(founders,'C7:C9');fmt(founders,'C7:C10',pct);fmt(founders,'D7:G10',money);
value(founders,'B10','Total');for(const c of 'CDEFG')form(founders,c+'10','SUM('+c+'7:'+c+'9)');
cell(founders,'C10').conditionalFormats.addCustom('=C10<>1',bad);
cell(founders,'B10:G10').format.font.bold=true;
start(monthly,'Monthly profit, cash flow and GST in INR',[18,...Array(16).fill(19)]);
header(monthly,6,['Month','Net revenue','Expenses','Payroll','Commissions','Subscriptions','Total costs','Profit','Receipts','Other inflows','Cash out','Net flow','Output GST','Input credit','GST paid','GST change','Reserve target']);
for(let r=7;r<=18;r++){
  const put=(c,f)=>form(monthly,c+r,f);
  put('B','DATE(YEAR(Settings!$C$7),MONTH(Settings!$C$7)+'+(r-18)+',1)');
  const sum=(s,a,d,extra='')=>'SUMIFS('+rng(s,a)+','+rng(s,d)+',">="&$B'+r+','+rng(s,d)+',"<"&EDATE($B'+r+',1)'+extra+')';
  put('C',sum('Invoices','I','D'));
  ['expense','payroll','commission','subscription'].forEach((k,i)=>put(col(i+2),sum('Entries','O','C',','+rng('Entries','D')+',"'+k+'"')));
  put('H','SUM(D'+r+':G'+r+')');put('I','C'+r+'-H'+r);
  put('J',sum('Receipts','H','D'));
  put('K',sum('Entries','P','J',','+rng('Entries','P')+',">0"'));
  put('L','-'+sum('Entries','P','J',','+rng('Entries','P')+',"<0"'));
  put('M','J'+r+'+K'+r+'-L'+r);
  put('N',sum('Invoices','H','D'));put('O',sum('Entries','H','C',','+rng('Entries','I')+',"Approved"'));
  put('P',sum('Entries','G','C',','+rng('Entries','D')+',"gst",'+rng('Entries','I')+',"Approved"'));
  put('Q','N'+r+'-O'+r+'-P'+r);
  put('R','IF(Settings!$C$11="","",ROUND(C'+r+'*Settings!$C$11,2))');
}
fmt(monthly,'B7:B18','mmm yyyy');fmt(monthly,'C7:R18',money);
monthly.freezePanes.freezeRows(6);
for(const c of 'BCDEFGJKLNOPR')cell(monthly,c+'7:'+c+'18').format.font.color=green;
for(const c of 'HIMQ')cell(monthly,c+'7:'+c+'18').format.font.bold=true;
start(dash,'Halcan Tech Media finance dashboard',[24,21,21,21,21,21,21],38);
dash.tabColor=blue;settings.tabColor='#7AA9FE';
const ledger=(kind)=>'SUMIFS('+rng('Entries','G')+','+rng('Entries','D')+',"'+kind+'",'+rng('Entries','I')+',"Approved")';
const total=(s,a)=>'SUM('+rng(s,a)+')';
header(dash,5,['Report month','Net revenue','Costs','Profit','Receipts','Net flow','Reserve target']);
['B','C','H','I','J','M','R'].forEach((c,i)=>form(dash,col(i)+'6','Monthly!'+c+'18'));
fmt(dash,'B6','mmm yyyy');fmt(dash,'C6:H6',money);
header(dash,8,['All records','Outstanding','Overdue','Book cash','Reserve held','Free cash','Bank difference']);
value(dash,'B9','Current balances');
[total('Invoices','K'),total('Invoices','M'),ledger('opening')+'+'+total('Receipts','H')+'+'+total('Entries','P'),ledger('reserve')+'-'+ledger('release'),'E9-F9','E9-'+ledger('opening')+'-'+total('Bank','D')].forEach((f,i)=>form(dash,col(i+1)+'9',f));
fmt(dash,'C9:H9',money);fmt(dash,'H9','#,##0.00;(#,##0.00);0.00');
cell(dash,'D9').conditionalFormats.addCustom('=D9>0',bad);
cell(dash,'H9').conditionalFormats.addCustom('=ABS(H9)>0.005',bad);
header(dash,11,['Month','Revenue','Costs','Profit','Cash flow','GST change','Reserve target']);
for(let r=12;r<=23;r++){
  form(dash,'B'+r,'TEXT(Monthly!B'+(r-5)+',"mmm yy")');
  ['C','H','I','M','Q','R'].forEach((a,i)=>form(dash,col(i+1)+r,'Monthly!'+a+(r-5)));
  if(r%2===0)cell(dash,'B'+r+':H'+r).format.fill='#F6F9FD';
}
fmt(dash,'C12:H23',money);
for(const [c,range,title,from,to] of [['bar',['B11:D23'],'Revenue and costs (₹)','B25','D37'],['line',['B11:B23','F11:F23'],'Net cash flow (₹)','E25','H37']]){
  const chart=dash.charts.add(c,range.length===1?cell(dash,range[0]):range.map(a=>cell(dash,a)));
  chart.setPosition(from,to);chart.title=title;chart.hasLegend=c==='bar';
  chart.apply({titleTextStyle:{fontSize:12,typeface:font},xAxis:{axisType:'textAxis',majorGridlines:null},yAxis:{numberFormatCode:'#,##0',numberFormatSourceLinked:false,majorGridlines:{fill:'#F2F2F2',width:1}}});
  chart.series.items.forEach((s,i)=>{s.fill=i?'#87A3C6':blue;if(c==='line')s.line={style:'solid',fill:blue,width:2}});
}
start(guide,'Start here | For your agent (and you)',[26,108]);guide.tabColor='#5C8497';
header(guide,6,['Area','How to update and check']);
const instructions=[
['Source','Halcan admin export. Changes here stay in this copy. Download again for updated portal records.'],
['Reporting period','Set Settings C7 to a date in the last month you want to review. Dashboard balances include all records.'],
['Capacity','Each register covers rows 7 to '+last+'. Re-export from Finance for a longer register. Keep book IDs unique.'],
['Clients','Add a client ID and name before recording a bill. The ledger totals instalments and verified receipts.'],
['Invoices','Enter one row per invoice with dates, gross and included GST. Use Settings C15 and D15 for a standard split.'],
['Receipts','Enter invoice ID, date, amount and reference. Verify against the bank before selecting Verified.'],
['Costs','Use Entries for payroll, expenses, subscriptions and commissions. Record each cost once, then add its paid date.'],
['Sales','Enter one commission per eligible client after activation and verified advance. Use Settings C18 to check the total.'],
['Funding','Use capital, loan or repayment and the exact founder name. Enter the date again under Paid date for cash flows.'],
['Cash','Use opening once for starting cash. Enter reserve and release separately. Neither counts as an operating expense.'],
['Bank','Match signed amounts by book ID. Review duplicate and unmatched lines even if the total difference is zero.'],
['GST','Enter eligible GST within gross costs and gst for remittances. Monthly GST change is output less credits and remittances.'],
['Profit','Service revenue uses invoice issue dates. Costs use approved record dates. Exclude ad budgets.'],
['Checks','Review flagged invoices, negative loan balances and bank differences. Compare totals to the original statements.']];
guide.getRangeByIndexes(6,1,instructions.length,2).values=instructions;
cell(guide,'C7:C20').format.wrapText=true;cell(guide,'B7:C20').format.rowHeight=34;
cell(guide,'B7:B20').format.font.bold=true;
wb.recalculate();
const output=await SpreadsheetFile.exportXlsx(wb);
const file='Halcan-Finance.xlsx';
await output.save(file);
if(review){
  const saved=await SpreadsheetFile.importXlsx(await FileBlob.load(file));
  console.log((await saved.inspect({kind:'table',range:'Dashboard!B5:H9',include:'values,formulas',maxChars:800})).ndjson);
  console.log((await saved.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME[?]|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:5}})).ndjson);
  for(const name of names){
    const s=saved.worksheets.getItem(name);
    const range={Dashboard:'A1:H37',Monthly:'A1:R18','START.HERE':'A1:C20',Settings:'A1:F19'}[name]||'A1:'+({Clients:'G',Invoices:'M',Receipts:'I',Entries:'R',Bank:'H',Founders:'G'})[name]+'10';
    const blob=await wb.render({sheetName:name,range,scale:0.8,format:'png'});
    await fs.writeFile(name+'.png',new Uint8Array(await blob.arrayBuffer()));
  }
  const sheet=n=>saved.worksheets.getItem(n);
  sheet('Clients').getRange('B7:C7').values=[[1,'Example']];
  sheet('Invoices').getRange('B7:H7').values=[[1,1,data.month,'Advance',40000,1180,180]];
  sheet('Receipts').getRange('B7:G7').values=[['P1',1,data.month,'Example',400,'Verified']];
  saved.recalculate();
  console.log('test',sheet('Invoices').getRange('I7:M7').values,sheet('Dashboard').getRange('B6:H6').values);
}
