import streamlit as st
from PIL import Image, ImageDraw, ImageFont
import io

# --- 页面配置 ---
st.set_page_config(
    page_title="小红书封面生成器 Pro",
    page_icon="📕",
    layout="wide"
)

# --- 核心处理逻辑 ---
class CoverMaker:
    def __init__(self):
        self.target_width = 1200
        self.target_height = 1600
        self.target_ratio = 0.75  # 3:4

    def process_image(self, image_file):
        """加载并裁剪背景底图"""
        img = Image.open(image_file)
        # 强制转为RGB，确保底图没有透明通道
        if img.mode != "RGB":
            img = img.convert("RGB")
            
        img_ratio = img.width / img.height

        if img_ratio > self.target_ratio:
            # 图片过宽，裁剪两边
            new_width = int(img.height * self.target_ratio)
            offset = (img.width - new_width) // 2
            img = img.crop((offset, 0, offset + new_width, img.height))
        else:
            # 图片过高，裁剪上下
            new_height = int(img.width / self.target_ratio)
            offset = (img.height - new_height) // 2
            img = img.crop((0, offset, img.width, offset + new_height))
            
        return img.resize((self.target_width, self.target_height), Image.LANCZOS)

    def add_sticker(self, base_img, sticker_file, x_pos, y_pos, scale_percent):
        """[新增功能] 粘贴透明PNG素材"""
        sticker = Image.open(sticker_file)
        # 关键：确保素材是RGBA模式（带有透明通道）
        if sticker.mode != "RGBA":
            sticker = sticker.convert("RGBA")

        # 计算缩放后的尺寸
        new_width = int(sticker.width * (scale_percent / 100))
        new_height = int(sticker.height * (scale_percent / 100))
        
        if new_width > 0 and new_height > 0:
            sticker_resized = sticker.resize((new_width, new_height), Image.LANCZOS)
            
            # 粘贴操作：paste(要贴的图, 坐标(左上角), mask=遮罩)
            # 使用 sticker本身作为 mask，Pillow会自动识别透明区域
            base_img.paste(sticker_resized, (x_pos, y_pos), mask=sticker_resized)

    def draw_text(self, img, text, font, color, stroke_color, stroke_width, y_pos):
        """绘制居中描边文字"""
        draw = ImageDraw.Draw(img)
        
        # 计算文字大小
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        # 计算居中X坐标
        x = (self.target_width - text_width) / 2
            
        # 绘制描边
        if stroke_width > 0:
            for adj_x in range(-stroke_width, stroke_width+1):
                for adj_y in range(-stroke_width, stroke_width+1):
                    draw.text((x+adj_x, y_pos+adj_y), text, font=font, fill=stroke_color)
        
        # 绘制主体
        draw.text((x, y_pos), text, font=font, fill=color)
        
        return text_height  # 返回文字高度供后续排版参考

# --- 侧边栏：设置区 ---
st.sidebar.title("🛠️ 封面设置")
st.sidebar.info("💡 提示：请先上传背景图")

st.sidebar.markdown("### 1. 基础素材")
uploaded_img = st.sidebar.file_uploader("背景图 (必选)", type=["jpg", "png", "jpeg"], key="bg")
uploaded_font = st.sidebar.file_uploader("字体文件 (推荐)", type=["ttf", "otf"], key="font")

# [新增] 装饰素材区域
st.sidebar.markdown("---")
st.sidebar.markdown("### 2. 装饰素材 (PNG)")
uploaded_sticker = st.sidebar.file_uploader("上传透明贴纸 (可选)", type=["png"], key="sticker")

sticker_settings = {}
if uploaded_sticker:
    # 只有上传了贴纸才显示调整控件
    sticker_settings["scale"] = st.sidebar.slider("贴纸缩放 (%)", 10, 300, 50, help="调整贴纸大小")
    # 坐标范围设置得稍微大一点，允许把贴纸移出画面一部分
    sticker_settings["x"] = st.sidebar.slider("贴纸 X 位置 (左右)", -200, 1200, 50)
    sticker_settings["y"] = st.sidebar.slider("贴纸 Y 位置 (上下)", -200, 1600, 50)

st.sidebar.markdown("---")
st.sidebar.markdown("### 3. 标题文字")
main_text = st.sidebar.text_input("主标题", "爆款封面速成")
main_color = st.sidebar.color_picker("主标题颜色", "#FFFFFF")
main_size = st.sidebar.slider("主标题大小", 50, 300, 160)
main_stroke = st.sidebar.slider("主标题描边粗细", 0, 20, 8)

st.sidebar.markdown("---")
st.sidebar.markdown("### 4. 副标题文字")
sub_text = st.sidebar.text_input("副标题", "加入PNG素材，层次感拉满！")
sub_color = st.sidebar.color_picker("副标题颜色", "#FFD700") # 金色
sub_size = st.sidebar.slider("副标题大小", 30, 200, 70)
sub_stroke = st.sidebar.slider("副标题描边粗细", 0, 20, 4)

st.sidebar.markdown("---")
st.sidebar.markdown("### 5. 全局布局")
text_y_start = st.sidebar.slider("文字起始垂直位置", 0, 1600, 500, help="控制主标题距离顶部的距离")
line_spacing = st.sidebar.slider("主副标题间距", 0, 200, 30)
stroke_color_pick = st.sidebar.color_picker("通用描边颜色", "#000000")

# --- 主页面：预览区 ---
st.title("📕 小红书封面制作工具 Pro")

if uploaded_img:
    maker = CoverMaker()
    
    # 1. 处理背景 (底图)
    try:
        base_img = maker.process_image(uploaded_img)
    except Exception as e:
        st.error(f"图片处理出错: {e}")
        st.stop()

    # 创建用于绘制的副本
    preview_img = base_img.copy()

    # [新增] 2. 处理贴纸 (位于背景之上，文字之下)
    if uploaded_sticker:
        try:
            maker.add_sticker(
                preview_img, 
                uploaded_sticker, 
                sticker_settings["x"], 
                sticker_settings["y"], 
                sticker_settings["scale"]
            )
        except Exception as e:
            st.warning(f"贴纸加载失败，请确保是有效的PNG文件: {e}")

    # 3. 加载字体
    font_path = uploaded_font if uploaded_font else "arial.ttf"
    try:
        main_font = ImageFont.truetype(font_path, main_size)
        sub_font = ImageFont.truetype(font_path, sub_size)
    except:
        if not uploaded_font:
             st.warning("⚠️ 未上传字体，使用系统默认字体，效果可能不佳。建议在侧边栏上传 .ttf 文件。")
        main_font = ImageFont.load_default()
        sub_font = ImageFont.load_default()

    # 4. 绘制文字 (位于最上层)
    # 绘制主标题
    h1_height = maker.draw_text(preview_img, main_text, main_font, main_color, stroke_color_pick, main_stroke, text_y_start)
    
    # 绘制副标题 (位置自动计算在主标题下方)
    sub_y_pos = text_y_start + h1_height + line_spacing
    maker.draw_text(preview_img, sub_text, sub_font, sub_color, stroke_color_pick, sub_stroke, sub_y_pos)

    # 5. 展示与下载
    col1, col2 = st.columns([1.5, 1])
    
    with col1:
        st.image(preview_img, caption="最终效果预览", use_container_width=True)
    
    with col2:
        st.success("✨ 封面制作完成！")
        st.write("现在的封面包含了背景、PNG装饰和两层文字。")
        
        # 将图片转为二进制流供下载
        buf = io.BytesIO()
        preview_img.save(buf, format="JPEG", quality=98)
        byte_im = buf.getvalue()

        st.download_button(
            label="📥 下载高清成品 (JPEG)",
            data=byte_im,
            file_name="xhs_cover_pro.jpg",
            mime="image/jpeg",
            use_container_width=True,
        )

else:
    st.info("👈 请在左侧侧边栏第 1 步上传一张【背景图】开始制作。")