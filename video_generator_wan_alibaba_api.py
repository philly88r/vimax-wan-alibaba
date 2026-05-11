"""
Alibaba Cloud Wan Video Generator for ViMax
Drop-in replacement for Google Veo — uses Alibaba's DashScope API.
Supports: Wan 2.1, 2.5, 2.6, 2.7 models.

Wan 2.7 (April 2026) is the latest and best:
- Thinking Mode for better prompt understanding
- Text-to-Video, Image-to-Video, Reference-to-Video
- Native audio sync, multi-shot, up to 15 seconds at 1080p
- First + last frame control
"""

import logging
from typing import List, Literal
import asyncio
import base64
import aiohttp
from interfaces.video_output import VideoOutput


class VideoGeneratorWanAlibabaAPI:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://dashscope.aliyuncs.com",
        t2v_model: str = "wan2.1-t2v-turbo",
        ff2v_model: str = "wanx2.1-i2v-turbo",
        flf2v_model: str = "wanx2.1-i2v-turbo",
        rate_limiter=None,
    ):
        """
        Alibaba Cloud Wan Video Generator.

        Args:
            api_key: DashScope API key (starts with sk-...)
            base_url: DashScope API base URL
                China: https://dashscope.aliyuncs.com
                Singapore (intl): https://dashscope-intl.aliyuncs.com
            t2v_model: Text-to-video model name
            ff2v_model: First-frame image-to-video model name
            flf2v_model: First-and-last-frame image-to-video model name
            rate_limiter: Optional rate limiter
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.t2v_model = t2v_model
        self.ff2v_model = ff2v_model
        self.flf2v_model = flf2v_model
        self.rate_limiter = rate_limiter

    def _get_model(self, num_images: int) -> str:
        if num_images == 0:
            return self.t2v_model
        elif num_images == 1:
            return self.ff2v_model
        elif num_images == 2:
            return self.flf2v_model
        else:
            raise ValueError("reference_image_paths must contain 0, 1, or 2 images.")

    def _image_to_b64(self, path: str) -> str:
        """Read an image file and return a data URI with base64 encoding."""
        import mimetypes
        mime = mimetypes.guess_type(path)[0] or "image/png"
        with open(path, "rb") as f:
            data = base64.b64encode(f.read()).decode("utf-8")
        return f"data:{mime};base64,{data}"

    def _resolution_to_size(self, resolution: str) -> str:
        """Convert resolution label to DashScope size parameter."""
        mapping = {
            "480p": "854*480",
            "720p": "1280*720",
            "1080p": "1920*1080",
        }
        return mapping.get(resolution, "1280*720")

    async def create_video_generation_task(
        self,
        prompt: str,
        reference_image_paths: List[str],
        resolution: Literal["480p", "720p", "1080p"] = "720p",
        aspect_ratio: str = "16:9",
        fps: Literal[16, 24] = 16,
        duration: int = 5,
        negative_prompt: str = "",
        shot_type: str = "single",
    ) -> str:
        """
        Create a video generation task on DashScope and return the task ID.

        Args:
            prompt: Text prompt describing the video
            reference_image_paths: List of 0, 1, or 2 reference images
            resolution: Output resolution (480p, 720p, 1080p)
            aspect_ratio: Aspect ratio (16:9, 9:16, 1:1)
            fps: Frames per second
            duration: Video duration in seconds (2-15)
            negative_prompt: Elements to exclude
            shot_type: "single" or "multi" for multi-shot narratives

        Returns:
            Task ID string
        """
        model = self._get_model(len(reference_image_paths))

        logging.info(f"Calling Alibaba Wan ({model}) to generate video...")

        url = f"{self.base_url}/api/v1/services/aigc/video-generation/video-synthesis"

        # Build request payload
        input_data = {"prompt": prompt}
        if negative_prompt:
            input_data["negative_prompt"] = negative_prompt

        # Add reference images
        if len(reference_image_paths) >= 1:
            input_data["img_url"] = self._image_to_b64(reference_image_paths[0])
        if len(reference_image_paths) >= 2:
            input_data["last_frame_img_url"] = self._image_to_b64(reference_image_paths[1])

        parameters = {
            "size": self._resolution_to_size(resolution),
            "duration": duration,
        }

        # Wan 2.6+ supports shot_type and prompt_extend
        if shot_type == "multi":
            parameters["shot_type"] = "multi"
            parameters["prompt_extend"] = True

        payload = {
            "model": model,
            "input": input_data,
            "parameters": parameters,
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-DashScope-Async": "enable",
        }

        # Retry logic for task creation
        max_retries = 5
        for attempt in range(max_retries):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(url, headers=headers, json=payload) as response:
                        response_json = await response.json()
                        logging.debug(f"DashScope response: {response_json}")

                        if "output" in response_json and "task_id" in response_json["output"]:
                            task_id = response_json["output"]["task_id"]
                            break
                        elif "code" in response_json:
                            error_msg = response_json.get("message", response_json.get("code", "Unknown error"))
                            logging.error(f"DashScope API error: {error_msg}")
                            if attempt < max_retries - 1:
                                wait = 3 * (2 ** attempt)
                                logging.info(f"Retrying in {wait}s... (attempt {attempt + 1}/{max_retries})")
                                await asyncio.sleep(wait)
                                continue
                            raise ValueError(f"DashScope API error: {error_msg}")
                        else:
                            raise ValueError(f"Unexpected response: {response_json}")

            except aiohttp.ClientError as e:
                logging.error(f"Network error: {e}. Retrying in 3s... (attempt {attempt + 1}/{max_retries})")
                if attempt < max_retries - 1:
                    await asyncio.sleep(3)
                    continue
                raise

        logging.info(f"Video generation task created. Task ID: {task_id}")
        return task_id

    async def query_video_generation_task(self, task_id: str) -> str:
        """
        Poll the DashScope task API until the video is ready.

        Args:
            task_id: The task ID to poll

        Returns:
            Video URL string (valid for 24 hours)
        """
        url = f"{self.base_url}/api/v1/tasks/{task_id}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
        }

        while True:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(url, headers=headers) as response:
                        response_json = await response.json()

            except Exception as e:
                logging.error(f"Error querying task status: {e}. Retrying in 3s...")
                await asyncio.sleep(3)
                continue

            output = response_json.get("output", {})
            status = output.get("task_status", "")

            if status == "SUCCEEDED":
                # Extract video URL from the results
                results = output.get("video_url", "")
                if not results:
                    # Some models return results in a list
                    results_list = output.get("results", [])
                    if results_list:
                        results = results_list[0].get("url", results_list[0].get("video_url", ""))

                if not results:
                    # Try the entire output for video_url
                    results = output.get("task_result", {}).get("video_url", "")

                if results:
                    logging.info(f"Video generation succeeded. URL: {results}")
                    return results
                else:
                    logging.error(f"No video URL in response: {response_json}")
                    raise ValueError("Video generation succeeded but no video URL found.")

            elif status == "FAILED":
                error_msg = output.get("message", output.get("code", "Unknown"))
                logging.error(f"Video generation failed: {error_msg}. Full response: {response_json}")
                raise ValueError(f"Video generation failed: {error_msg}")

            else:
                # PENDING or RUNNING
                logging.info(f"Video generation in progress (status: {status}). Checking again in 5s...")
                await asyncio.sleep(5)

    async def generate_single_video(
        self,
        prompt: str,
        reference_image_paths: List[str],
        resolution: Literal["480p", "720p", "1080p"] = "720p",
        aspect_ratio: str = "16:9",
        fps: Literal[16, 24] = 16,
        duration: int = 5,
        negative_prompt: str = "",
        shot_type: str = "single",
        **kwargs,
    ) -> VideoOutput:
        """
        Generate a single video — the main interface method for ViMax.

        Args:
            prompt: Text prompt describing the video
            reference_image_paths: List of 0, 1, or 2 reference images
            resolution: Output resolution
            aspect_ratio: Aspect ratio
            fps: Frames per second
            duration: Duration in seconds (2-15)
            negative_prompt: Elements to exclude
            shot_type: "single" or "multi"

        Returns:
            VideoOutput with fmt="url", ext="mp4", data=video_url
        """
        task_id = await self.create_video_generation_task(
            prompt=prompt,
            reference_image_paths=reference_image_paths,
            resolution=resolution,
            aspect_ratio=aspect_ratio,
            fps=fps,
            duration=duration,
            negative_prompt=negative_prompt,
            shot_type=shot_type,
        )

        # Apply rate limiting before polling
        if self.rate_limiter:
            await self.rate_limiter.acquire()

        video_url = await self.query_video_generation_task(task_id)
        return VideoOutput(fmt="url", ext="mp4", data=video_url)
