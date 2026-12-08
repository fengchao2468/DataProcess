import yaml
from paddlex.inference.pipelines import load_pipeline_config

def to_pure_dict(obj):
    if isinstance(obj, dict):
        return {str(k): to_pure_dict(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [to_pure_dict(item) for item in obj]
    return obj

if __name__ == "__main__":
    # 1. 加载完整的官方默认配置（包含所有必需的子模块和参数）
    config = load_pipeline_config("PP-StructureV3")

    # 2. 在完整配置上修改你的表格参数
    table_cfg = config["SubPipelines"]["TableRecognition"]
    table_cfg["use_wireless_table_cells_trans_to_html"] = True
    table_cfg["use_ocr_results_with_table_cells"] = True
    table_cfg["SubModules"]["WirelessTableCellsDetection"]["threshold"] = 0.2

    pure_config = to_pure_dict(config)

    with open("./PP-StructureV3.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(pure_config, f, allow_unicode=True, sort_keys=False)
    print("完整配置文件已生成")
