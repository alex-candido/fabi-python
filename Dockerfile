# Use an official Python runtime as a parent image
FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Copy the requirements file into the container at /app
COPY python/requirements.txt .

# Install any needed packages specified in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application's code into the container at /app
COPY python/crop_images.py .
COPY python/slice_page.py .

# Run a long-lived process to keep the container alive for `docker exec`
CMD ["tail", "-f", "/dev/null"]
