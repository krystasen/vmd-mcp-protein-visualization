# VMD/MCP 蛋白质结构可视化工作流

这份参考文件描述一套可复用的“真实结构坐标 → VMD 场景 → Tachyon 图像 → 局部嵌套放大”流程。示例中的残基编号只是占位符；换体系时必须从输入结构核对编号和原子名。

## 1. 环境与 MCP 调用

### 安装

在存放 `vmd_mcp/` 的目录中创建虚拟环境并安装 MCP 依赖：

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-vmd.txt
```

客户端使用 stdio：

```json
{
  "mcpServers": {
    "vmd": {
      "command": "python",
      "args": ["-m", "vmd_mcp.server"],
      "env": {
        "PYTHONPATH": "C:\\path\\to\\vmd-mcp",
        "VMD_MCP_VMD_PATH": "C:\\Program Files\\University of Illinois\\VMD\\vmd.exe"
      }
    }
  }
}
```

Windows 上如果资源显示 `exited (1)`，优先检查 `PYTHONPATH` 和实际启动 Python：

```powershell
$env:PYTHONPATH = "C:\path\to\vmd-mcp"
python -B -c "import vmd_mcp; print(vmd_mcp.__file__)"
python -B -m vmd_mcp.server
```

`No module named 'vmd_mcp'` 是 Python 导入路径问题，不是 VMD 可执行文件问题。修改桌面客户端或资源库配置后，需要重载 MCP 网关；不要同时启动多个服务实例。

### 推荐调用顺序

交互式检查：

```text
vmd_status()
launch_vmd(structure_file=..., script=...)
load_molecule(structure_file=..., trajectory_file=...)
execute_tcl(script=...)
render_image(output_file=..., width=..., height=..., background="white")
close_vmd()
```

批处理成图：

```text
run_tcl_batch(
  structure_file="/path/to/structure.pdb",
  script="... Tcl scene ...",
  timeout_seconds=120
)
```

批处理脚本中使用 `render Tachyon scene.dat`，然后用本地 Tachyon 可执行文件导出 BMP。GUI 的 `render_image` 适合快速预览，不应被当作高分辨率最终渲染器。

## 2. 输入结构审计

在载入 VMD 前建立 `manifest.json`，至少包含：

```json
{
  "structure": "relative/path/model.pdb",
  "chain": "A",
  "altloc_rule": "keep blank and A",
  "protein_range": "documented selection",
  "ligand": {"resname": "LIG", "resid": 600},
  "highlight": ["TYR537", "TRP383"],
  "source": "PDB ID or local provenance"
}
```

核对事项：

1. 只使用指定链；不要把同一结构的 B 链或另一套 altloc 混进来。
2. 记录配体重原子数和名称。PDB 与 GRO 的单位不同：PDB 通常为 Å，GRO 坐标为 nm。
3. 对多体系比较，先用共同的 Cα 选择做刚体拟合；蛋白和配体一起变换。输出拟合 RMSD。
4. 不用配体周期镜像时，检查配体是否离蛋白异常远；周期平移必须记录平移向量。
5. 选芳香环时使用实际环原子名称。Tyr 常用 `CG CD1 CD2 CE1 CE2 CZ`；Trp 常用 `CG CD1 CD2 NE1 CE2 CE3 CZ2 CZ3 CH2`。原子缺失应直接报错。

## 3. 蛋白与螺旋的 VMD 表达

基础设置：

```tcl
display projection Orthographic
axes location Off
color Display Background white
display depthcue off
display ambientocclusion on
display shadows on
display aoambient 0.81
display aodirect 0.50
```

螺旋表示：

```tcl
mol representation NewCartoon 0.27 32 4.1 0
mol color ColorID 17
mol selection "protein and chain A and resid 536 to 544"
mol material AOChalky
mol addrep $id
```

不要把“局部选出的残基”误称为完整的二级结构，除非输入结构的 HELIX 记录或 DSSP 支持这种命名。论文式图常只保留 H3/H5/H11/H12 等关键螺旋，局部图可隐藏其余蛋白。

## 4. 残基与配体的粗棍棒、元素颜色、芳环内圆

在局部机制图中，用真实原子坐标绘制粗棍棒：

- 4-OHT/E2/BPA 等配体的碳：黄色；
- Tyr/Trp 的碳：跟随其所在螺旋颜色；
- O：红色；N：蓝色；
- 每条键由两个半段组成，颜色在键的中点切换；原子球半径与键半径一致，避免独立彩色小球“漂浮”；
- 芳环内圆使用环原子坐标的平面法向量构造。它是视觉辅助，不是额外的化学键，也不能代替真实环原子。

通用 Tcl 思路：

```tcl
set carbon_color 17
set oxygen_color 21
set nitrogen_color 22
set bond_radius 0.23

# 对每个真实原子绘制与元素匹配的 sphere；
# 对每条真实 bond，从两端向键中点各绘制半段 cylinder。
# 环内圆：用环原子质心、拟合平面法向量和两个正交平面向量生成 72 个点，
# 依次连接相邻点；只作为视觉层，不改分子拓扑。
```

必须从 `atomselect ... getbonds` 读取键连接，而不是根据投影图猜键。每个结构在渲染日志中记录原子数、键数和每个芳环的原子列表。

## 5. 相机与视角选择

先做低分辨率角度扫描。每个候选角度检查：

- 芳环是否被螺旋挡住；
- 两个关键残基是否在投影中重叠；
- 配体是否仍位于口袋内；
- H12/H5 的相对位置是否可读；
- 标签引线是否有足够的空白区域。

相机确定后不要为每张体系单独调整角度。比较图必须共享相机；其它结构通过共同 Cα 拟合对齐。

## 6. “大局部 → 小局部”嵌套放大

推荐布局：

1. 左侧显示较大的局部口袋：保留 H3、H5、H11、H12、配体及必要背景。
2. 用细实线框出包含目标残基对的区域。
3. 从框的两个角引出虚线到右侧放大框。
4. 右侧使用同一个相机和同一组坐标，只改变显示尺度；背景螺旋降到约 15–20% 不透明度。
5. 右侧只保留关键残基的粗棍棒、芳环内圆和机理箭头。
6. 箭头放在两个芳环之间。若标注空穴，使用 `h⁺`；电子转移方向应明确写在图注中，而不是把正号画成某个原子的电荷测量。

示意性的 SVG/组图层次：

```text
parent local structure
  └── crop rectangle
      ├── dashed connector 1
      ├── dashed connector 2
      └── inset: faded parent context + enlarged real side chains + h+ arrow
```

## 7. Tachyon 导出与透明背景

建议最终场景：

```powershell
tachyon scene.dat -format BMP -o scene.bmp -res 2880 2880 -numthreads 8 -aasamples 8 -shadow_filter_off -trans_vmd
```

BMP 是 BGR、bottom-up、54 字节头。导出 PNG 时必须检查宽高、位深和文件长度；透明背景应由单独 coverage/mask pass 计算，不要把白色背景直接当作透明。白底 PNG 与透明 PNG 合成后应在像素级相同。

SVG 可以把 VMD 渲染作为嵌入图像，同时把标签、引线、裁剪框和箭头保留为可编辑的 SVG 对象。分子本身若需完全矢量化，应使用专门的分子图形输出；不能把嵌入位图误称为完全矢量分子模型。

## 8. 质量检查清单

- [ ] 输入链、altloc、配体和残基编号记录在 manifest。
- [ ] 关键残基的环原子完整，芳环内圆只作为辅助层。
- [ ] 蛋白、配体和残基位置来自同一真实结构或有明确刚体拟合来源。
- [ ] 多体系比较使用共同相机和同一尺度定义。
- [ ] 颜色编码在碳、氧、氮和螺旋之间没有冲突。
- [ ] 标签、箭头和引线不遮挡结构；箭头方向有图注解释。
- [ ] 不把“氧化态结构”写成“MD 中观察到的瞬时转移”。
- [ ] 透明 PNG 的 alpha 非全 0/全 255，白底合成与白底 PNG 一致。
- [ ] PNG、SVG、Tcl、输入清单和渲染日志一起交付。
- [ ] 重新打开 SVG/PNG，并在最终印刷尺寸下检查标签可读性。

## 9. 常见故障

| 现象 | 首先检查 |
|---|---|
| Magpie 显示 `exited (1)` | `PYTHONPATH` 是否指向含 `vmd_mcp` 的目录；是否用同一个 Python 启动；重载网关 |
| `No module named vmd_mcp` | `python -B -c "import vmd_mcp"`；不要只在另一个终端设置环境变量 |
| VMD 能启动但 MCP 无工具 | 检查 stdio server 的 stderr；确认运行的是 `python -m vmd_mcp.server` |
| 局部残基不见 | 核对 chain/resid/resname/altloc 和实际原子名；不要静默跳过缺原子 |
| 配体远离口袋 | 检查 PDB/GRO 单位和周期盒平移；记录变换向量 |
| 环内圆像椭圆或消失 | 这是真实三维环面在当前视角的投影；先调整相机，不要改变环坐标 |
| 透明边缘出现白晕 | 使用独立 mask/coverage pass，并用 alpha 反混色；不要简单删除白像素 |
| 结构被裁掉 | 增大正交视野或重新平移相机；不要非等比例拉伸结构 |

## 10. 结果表述模板

> The structure was rendered from the specified chain and ligand coordinates using VMD/Tachyon. Selected helices and aromatic side chains are shown for visual context. The arrow denotes the modeled hole-transfer direction between the two highlighted residues; it is not a claim that a single transfer event was directly observed in the trajectory.


## 11. 干净的 overview 渲染规范

当目标是“蛋白本体 + ligand + 球形残基”时，默认不添加文字、残基标签、引线、箭头、端点连线或机理注释。球体只表示选定芳香残基的空间位置；它们不是额外原子，也不改变结构拓扑。

推荐的 VMD/Tachyon 设置：

```tcl
display projection Orthographic
axes location Off
color Display Background white
display ambientocclusion on
display shadows off
display aoambient 1.2
display aodirect 0.05
mol representation NewCartoon 0.34 96 4.05 0
```

这里的“柔光”不是把阴影完全抹掉，而是：

- 关闭硬边界的直接光阴影；
- 保留 ambient occlusion 产生的接触和遮挡层次；
- 使用较高 AO samples（建议 64 或更高）；
- 使用多束低强度白色补光，而不是一盏强方向光；
- 保持所有材质和元素颜色的 RGB 定义不变；
- 不用二维高斯模糊作为主要修图步骤，避免配体细键、芳环和球体边缘变糊。

NewCartoon 的第二个参数是网格分辨率。高分辨率结构应确认 VMD 读回的是 `NewCartoon 0.34 96 4.05 0`，不能只依赖脚本替换后未验证的文件名。

## 12. 高分辨率 Tachyon 与 SVG 输出

Windows 32-bit Tachyon 在高分辨率、高分辨率 NewCartoon 场景中可能崩溃或产生不完整图像。优先使用已核验的 64-bit Tachyon 运行时；至少检查：

- 渲染进程正常退出；
- 输出 PNG 的宽高与要求一致；
- 输出文件大小合理；
- 白色背景和结构轮廓均存在；
- 不以“进程启动”代替完成验证。

推荐先由 Tachyon 直接输出 PNG，再封装为 Illustrator 兼容的 SVG 1.1：

- 使用 `xlink:href`，不要只写 SVG2 的 `href`；
- 将 PNG 以内嵌 base64 形式放入 `<image>`；
- 若需要后期编辑的线条或标注，将它们作为独立 SVG 对象；
- 不把嵌入位图误称为完全矢量化分子图；
- 用 Illustrator 实际重新打开 SVG，确认图像是 embedded、无意外文字或外链。

对于当前的无标注 overview，最终 SVG 只应包含一个嵌入图像对象。若用户取消连接线，不能把旧的线对象留在 SVG 中。
