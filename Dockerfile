# Python 3.10 基础镜像
FROM python:3.10-slim

# 设置工作目录
WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目文件
COPY . .

# 创建数据目录（用于挂载）
RUN mkdir -p /app/data

# 暴露端口
EXPOSE 5000

# 默认命令：启动 Flask Web 服务
CMD ["python", "-m", "src", "serve", "--host", "0.0.0.0", "--port", "5000"]