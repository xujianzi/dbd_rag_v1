from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

pdfmetrics.registerFont(TTFont('SimHei', r'C:\Windows\Fonts\simhei.ttf'))
c = canvas.Canvas('tmp/pdfs/font_test.pdf')
c.setFont('SimHei', 20)
c.drawString(100, 700, '中文测试 ABC 123')
c.save()
print('ok')
