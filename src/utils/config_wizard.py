"""
Configuration Wizard for RSS Feed Processor
Interactive setup tool for first-run configuration and ongoing management.
"""

import json
import os
import subprocess
import sys
import urllib.request
import urllib.error
from typing import Dict, Optional, List
from pathlib import Path

# Import our utilities
try:
    from .ollama_inspector import OllamaInspector, ModelCapabilities
except ImportError:
    from ollama_inspector import OllamaInspector, ModelCapabilities


# Configuration file path
CONFIG_FILE = Path(__file__).parent.parent.parent / ".config.json"
RSS_FILE = Path(__file__).parent.parent.parent / "rss.txt"
LANGUAGE_OVERRIDE_FILE = (
    Path(__file__).parent.parent.parent / "feed_language_overrides.txt"
)
LANGUAGE_CACHE_FILE = Path(__file__).parent.parent.parent / ".feed_language_cache.json"


# AI Provider Information
AI_PROVIDERS = {
    "ollama": {
        "name": "Ollama",
        "type": "local",
        "cost": "Free",
        "requires_api_key": False,
        "description": "Run AI models locally on your machine",
        "setup_url": "https://ollama.com/download",
    },
    "lm_studio": {
        "name": "LM Studio",
        "type": "local",
        "cost": "Free",
        "requires_api_key": False,
        "description": "Run AI models locally with a GUI interface",
        "setup_url": "https://lmstudio.ai/",
    },
    "openai": {
        "name": "OpenAI",
        "type": "cloud",
        "cost": "Paid (GPT-4o-mini: ~$0.15/1M input tokens)",
        "requires_api_key": True,
        "description": "Cloud-based AI service from OpenAI",
        "setup_url": "https://platform.openai.com/api-keys",
        "warning": "Using OpenAI API will incur costs charged to your account. You are responsible for all token usage charges.",
    },
    "gemini": {
        "name": "Google Gemini",
        "type": "cloud",
        "cost": "Free tier available, then paid",
        "requires_api_key": True,
        "description": "Google's AI service with generous free tier",
        "setup_url": "https://aistudio.google.com/app/apikey",
        "warning": "Gemini has a free tier, but exceeding limits will incur costs at your risk.",
    },
    "claude": {
        "name": "Anthropic Claude",
        "type": "cloud",
        "cost": "Paid (Claude 3.5 Haiku: ~$0.80/1M input tokens)",
        "requires_api_key": True,
        "description": "Anthropic's Claude AI service",
        "setup_url": "https://console.anthropic.com/",
        "warning": "Using Claude API will incur costs charged to your account. You are responsible for all token usage charges.",
    },
}


def load_config() -> Optional[Dict]:
    """
    Load configuration from .config.json file.

    Returns:
        Configuration dictionary or None if file doesn't exist
    """
    if not CONFIG_FILE.exists():
        return None

    try:
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"Error loading configuration: {e}")
        return None


def save_config(config: Dict) -> bool:
    """
    Save configuration to .config.json file.

    Args:
        config: Configuration dictionary to save

    Returns:
        True if successful, False otherwise
    """
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(config, f, indent=2)
        return True
    except IOError as e:
        print(f"Error saving configuration: {e}")
        return False


def should_run_first_setup() -> bool:
    """
    Determine if first-time setup should be run.

    Returns:
        True if configuration doesn't exist or first_run_complete is False, False otherwise
    """
    config = load_config()
    if config is None:
        return True

    # Check if first run was completed
    return not config.get("first_run_complete", False)


def clear_screen():
    """Clear the terminal screen."""
    os.system("clear" if os.name != "nt" else "cls")


def print_header(title: str):
    """Print a formatted header."""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70 + "\n")


def print_section(title: str):
    """Print a section divider."""
    print(f"\n--- {title} ---\n")


def get_input(prompt: str, default: Optional[str] = None) -> str:
    """
    Get user input with optional default value.

    Args:
        prompt: Prompt to display
        default: Default value if user presses Enter

    Returns:
        User input or default value
    """
    if default:
        response = input(f"{prompt} [{default}]: ").strip()
        return response if response else default
    else:
        response = input(f"{prompt}: ").strip()
        return response


def get_yes_no(prompt: str, default: bool = True) -> bool:
    """
    Get yes/no input from user.

    Args:
        prompt: Prompt to display
        default: Default value (True for yes, False for no)

    Returns:
        True for yes, False for no
    """
    default_str = "Y/n" if default else "y/N"
    response = input(f"{prompt} [{default_str}]: ").strip().lower()

    if not response:
        return default

    return response in ["y", "yes"]


def validate_url(url: str) -> bool:
    """
    Validate if a string is a valid URL.

    Args:
        url: URL to validate

    Returns:
        True if valid URL, False otherwise
    """
    try:
        from urllib.parse import urlparse

        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def test_ollama_connection(server_url: str) -> bool:
    """
    Test connection to Ollama server.

    Args:
        server_url: Ollama server URL

    Returns:
        True if connection successful, False otherwise
    """
    try:
        inspector = OllamaInspector(server_url)
        return inspector.test_connection()
    except Exception as e:
        print(f"Connection failed: {e}")
        return False


def test_lm_studio_connection(server_url: str) -> bool:
    """
    Test connection to LM Studio server.

    Args:
        server_url: LM Studio server URL

    Returns:
        True if connection successful, False otherwise
    """
    try:
        url = f"{server_url.rstrip('/')}/v1/models"
        req = urllib.request.Request(url)

        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
            # Check if response has 'data' field (OpenAI format)
            return "data" in data

    except Exception as e:
        print(f"Connection failed: {e}")
        return False


def get_lm_studio_models(server_url: str) -> List[Dict]:
    """
    Get list of available models from LM Studio.

    Args:
        server_url: LM Studio server URL

    Returns:
        List of model dictionaries
    """
    try:
        url = f"{server_url.rstrip('/')}/v1/models"
        req = urllib.request.Request(url)

        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
            return data.get("data", [])

    except Exception as e:
        print(f"Failed to get models: {e}")
        return []


def display_model_info(model: ModelCapabilities, index: int):
    """Display formatted model information."""
    print(f"  [{index}] {model.name}")
    print(f"      Parameters: {model.parameters}, Size: {model.size}")
    print(f"      Context: {model.actual_context or model.context_window or 'Unknown'}")
    print(f"      Vision: {'Yes' if model.vision_capable else 'No'}")

    # Warning if context is low
    context = model.actual_context or model.context_window or 0
    if context > 0 and context < 4096:
        print(
            f"      WARNING: Context size ({context}) is below recommended minimum (4096)"
        )
    print()


def select_ollama_model(inspector: OllamaInspector, model_type: str) -> Optional[str]:
    """
    Interactive model selection for Ollama.

    Args:
        inspector: OllamaInspector instance
        model_type: 'text' or 'vision'

    Returns:
        Selected model name or None
    """
    print_section(f"Select {model_type.title()} Model")

    # Get appropriate models
    if model_type == "vision":
        models = inspector.get_vision_models(min_context=0)  # Show all vision models
        if not models:
            print("No vision-capable models found on server.")
            print("You can skip vision model selection or add one later.")
            return None
    else:
        models = inspector.get_text_models(min_context=0)  # Show all models
        if not models:
            print("No models found on server.")
            return None

    # Display models
    print(f"Available {model_type} models:\n")
    for i, model in enumerate(models, 1):
        display_model_info(model, i)

    # Get selection
    while True:
        if model_type == "vision":
            response = input(
                f"Select model [1-{len(models)}, or 's' to skip]: "
            ).strip()
            if response.lower() == "s":
                return None
        else:
            response = input(f"Select model [1-{len(models)}]: ").strip()

        try:
            index = int(response) - 1
            if 0 <= index < len(models):
                selected = models[index]

                # Warn about low context
                context = selected.actual_context or selected.context_window or 0
                if context > 0 and context < 4096:
                    print(
                        f"\nWARNING: This model has a context size of {context}, which is below"
                    )
                    print(
                        "the recommended minimum of 4096. It may not work well for long articles."
                    )
                    if not get_yes_no(
                        "Continue with this model anyway?", default=False
                    ):
                        continue

                return selected.name
            else:
                print(f"Please enter a number between 1 and {len(models)}")
        except ValueError:
            if model_type == "vision":
                print(
                    f"Please enter a number between 1 and {len(models)}, or 's' to skip"
                )
            else:
                print(f"Please enter a number between 1 and {len(models)}")


def select_lm_studio_model(server_url: str) -> Optional[str]:
    """
    Interactive model selection for LM Studio.

    Args:
        server_url: LM Studio server URL

    Returns:
        Selected model ID or None
    """
    print_section("Select LM Studio Model")

    models = get_lm_studio_models(server_url)

    if not models:
        print("No models found on LM Studio server.")
        print("Make sure you have loaded a model in LM Studio.")
        return None

    # Display models
    print("Available models:\n")
    for i, model in enumerate(models, 1):
        model_id = model.get("id", "unknown")
        print(f"  [{i}] {model_id}")
    print()

    # Get selection
    while True:
        response = input(f"Select model [1-{len(models)}]: ").strip()

        try:
            index = int(response) - 1
            if 0 <= index < len(models):
                return models[index].get("id")
            else:
                print(f"Please enter a number between 1 and {len(models)}")
        except ValueError:
            print(f"Please enter a number between 1 and {len(models)}")


def configure_ollama() -> Optional[Dict]:
    """
    Configure Ollama provider.

    Returns:
        Configuration dictionary or None if setup failed
    """
    print_section("Ollama Configuration")

    # Get server URL
    default_url = "http://localhost:11434"
    server_url = get_input("Enter Ollama server URL", default=default_url)

    # Test connection
    print("\nTesting connection to Ollama server...")
    if not test_ollama_connection(server_url):
        print("\nFailed to connect to Ollama server.")
        print(f"Please ensure Ollama is running at {server_url}")
        print(
            f"Visit {AI_PROVIDERS['ollama']['setup_url']} for installation instructions."
        )
        return None

    print("Connection successful!")

    # Initialize inspector
    inspector = OllamaInspector(server_url)

    # Select text model
    text_model = select_ollama_model(inspector, "text")
    if not text_model:
        print("Text model is required. Setup cancelled.")
        return None

    # Select vision model (optional)
    if get_yes_no("\nDo you want to configure a vision model?", default=False):
        vision_model = select_ollama_model(inspector, "vision")
    else:
        vision_model = None

    return {
        "ai_provider": "ollama",
        "ollama_base_url": server_url,
        "text_model": text_model,
        "vision_model": vision_model,
    }


def configure_lm_studio() -> Optional[Dict]:
    """
    Configure LM Studio provider.

    Returns:
        Configuration dictionary or None if setup failed
    """
    print_section("LM Studio Configuration")

    # Get server URL
    default_url = "http://localhost:1234"
    server_url = get_input("Enter LM Studio server URL", default=default_url)

    # Test connection
    print("\nTesting connection to LM Studio server...")
    if not test_lm_studio_connection(server_url):
        print("\nFailed to connect to LM Studio server.")
        print(f"Please ensure LM Studio is running with a model loaded at {server_url}")
        print(
            f"Visit {AI_PROVIDERS['lm_studio']['setup_url']} for installation instructions."
        )
        return None

    print("Connection successful!")

    # Select model
    model = select_lm_studio_model(server_url)
    if not model:
        print("Model selection is required. Setup cancelled.")
        return None

    print(
        f"\nNote: LM Studio will use the same model ({model}) for both text and vision tasks."
    )
    print("Make sure your model supports vision if you plan to use image validation.")

    return {
        "ai_provider": "lm_studio",
        "lm_studio_base_url": server_url,
        "text_model": model,
        "vision_model": model,  # LM Studio uses same model for both
    }


def configure_cloud_provider(provider: str) -> Optional[Dict]:
    """
    Configure a cloud AI provider (OpenAI, Gemini, or Claude).

    Args:
        provider: Provider name ('openai', 'gemini', or 'claude')

    Returns:
        Configuration dictionary or None if setup cancelled
    """
    provider_info = AI_PROVIDERS[provider]
    print_section(f"{provider_info['name']} Configuration")

    # Show cost warning
    if "warning" in provider_info:
        print("WARNING:")
        print(f"  {provider_info['warning']}")
        print()

        if not get_yes_no(
            "Do you accept the risk and want to continue?", default=False
        ):
            print("Setup cancelled.")
            return None

    # Get API key
    print(f"\nTo use {provider_info['name']}, you need an API key.")
    print(f"Get your API key from: {provider_info['setup_url']}")
    print()

    api_key = get_input(f"Enter your {provider_info['name']} API key")

    if not api_key:
        print("API key is required. Setup cancelled.")
        return None

    # Set default models based on provider
    if provider == "openai":
        text_model = "gpt-4o-mini"
        vision_model = "gpt-4o"
    elif provider == "gemini":
        text_model = "gemini-1.5-flash"
        vision_model = "gemini-1.5-flash"
    elif provider == "claude":
        text_model = "claude-3-5-haiku-20241022"
        vision_model = "claude-3-5-haiku-20241022"
    else:
        text_model = ""
        vision_model = ""

    print(f"\nDefault models will be used:")
    print(f"  Text: {text_model}")
    print(f"  Vision: {vision_model}")
    print()

    return {
        "ai_provider": provider,
        f"{provider}_api_key": api_key,
        "text_model": text_model,
        "vision_model": vision_model,
    }


def select_ai_provider() -> Optional[Dict]:
    """
    Interactive AI provider selection.

    Returns:
        Configuration dictionary or None if setup failed
    """
    print_section("AI Provider Selection")

    print("Available AI providers:\n")
    providers = list(AI_PROVIDERS.keys())

    for i, provider_key in enumerate(providers, 1):
        info = AI_PROVIDERS[provider_key]
        print(f"  [{i}] {info['name']} ({info['type']})")
        print(f"      {info['description']}")
        print(f"      Cost: {info['cost']}")
        print()

    # Get selection
    while True:
        response = input(f"Select AI provider [1-{len(providers)}]: ").strip()

        try:
            index = int(response) - 1
            if 0 <= index < len(providers):
                provider = providers[index]
                break
            else:
                print(f"Please enter a number between 1 and {len(providers)}")
        except ValueError:
            print(f"Please enter a number between 1 and {len(providers)}")

    # Configure selected provider
    if provider == "ollama":
        return configure_ollama()
    elif provider == "lm_studio":
        return configure_lm_studio()
    else:
        return configure_cloud_provider(provider)


def add_rss_feed(config: Dict) -> bool:
    """
    Add an RSS feed to the configuration.

    Args:
        config: Configuration dictionary

    Returns:
        True if feed was added, False otherwise
    """
    print_section("Add RSS Feed")

    feed_url = get_input("Enter RSS feed URL")

    if not feed_url:
        print("No URL provided.")
        return False

    if not validate_url(feed_url):
        print("Invalid URL format.")
        return False

    # Initialize rss_feeds list if not present
    if "rss_feeds" not in config:
        config["rss_feeds"] = []

    # Check if already exists
    if feed_url in config["rss_feeds"]:
        print("This feed is already in your configuration.")
        return False

    # Add to config
    config["rss_feeds"].append(feed_url)

    # Also append to rss.txt file
    try:
        # Ensure the file ends with a newline before appending
        if RSS_FILE.exists():
            with open(RSS_FILE, "rb") as f:
                f.seek(0, 2)  # Go to end of file
                if f.tell() > 0:  # File is not empty
                    f.seek(-1, 2)  # Go to last byte
                    last_char = f.read(1)
                    needs_newline = last_char != b"\n"
                else:
                    needs_newline = False
        else:
            needs_newline = False

        # Append the feed URL
        with open(RSS_FILE, "a") as f:
            if needs_newline:
                f.write("\n")
            f.write(f"{feed_url}\n")
        print(f"Feed added successfully!")
        return True
    except IOError as e:
        print(f"Error writing to rss.txt: {e}")
        # Remove from config since file write failed
        config["rss_feeds"].remove(feed_url)
        return False


def remove_rss_feed(config: Dict) -> bool:
    """
    Remove an RSS feed from the configuration.

    Args:
        config: Configuration dictionary

    Returns:
        True if feed was removed, False otherwise
    """
    print_section("Remove RSS Feed")

    if "rss_feeds" not in config or not config["rss_feeds"]:
        print("No feeds configured.")
        return False

    # Display feeds
    print("Current feeds:\n")
    for i, feed in enumerate(config["rss_feeds"], 1):
        print(f"  [{i}] {feed}")
    print()

    # Get selection
    response = input(
        f"Select feed to remove [1-{len(config['rss_feeds'])}, or 'c' to cancel]: "
    ).strip()

    if response.lower() == "c":
        return False

    try:
        index = int(response) - 1
        if 0 <= index < len(config["rss_feeds"]):
            feed_to_remove = config["rss_feeds"][index]

            # Remove from config
            config["rss_feeds"].pop(index)

            # Also remove from rss.txt file
            try:
                # Read all feeds
                with open(RSS_FILE, "r") as f:
                    feeds = [line.strip() for line in f if line.strip()]

                # Remove the feed
                feeds = [f for f in feeds if f != feed_to_remove]

                # Write back
                with open(RSS_FILE, "w") as f:
                    for feed in feeds:
                        f.write(f"{feed}\n")

                print(f"Feed removed successfully!")
                return True

            except IOError as e:
                print(f"Error updating rss.txt: {e}")
                # Re-add to config since file write failed
                config["rss_feeds"].insert(index, feed_to_remove)
                return False
        else:
            print(f"Please enter a number between 1 and {len(config['rss_feeds'])}")
            return False
    except ValueError:
        print("Invalid input.")
        return False


def view_all_feeds(config: Dict):
    """Display all configured RSS feeds."""
    print_section("RSS Feeds")

    if "rss_feeds" not in config or not config["rss_feeds"]:
        print("No feeds configured.")
        return

    print(f"Total feeds: {len(config['rss_feeds'])}\n")
    for i, feed in enumerate(config["rss_feeds"], 1):
        print(f"  {i}. {feed}")
    print()


def view_language_overrides():
    """Display all configured language overrides."""
    print_section("Language Overrides")

    if not LANGUAGE_OVERRIDE_FILE.exists():
        print("No language overrides configured.")
        print("\nYou can add overrides to force specific languages for feeds.")
        print("Example: macitynet.it = Italian")
        return

    try:
        with open(LANGUAGE_OVERRIDE_FILE, "r") as f:
            lines = [
                line.strip()
                for line in f
                if line.strip() and not line.strip().startswith("#")
            ]

        if not lines:
            print("No language overrides configured.")
            return

        print("Language Overrides")
        print("=" * 50)
        print()

        # Parse and display overrides
        overrides = []
        for line in lines:
            if "=" in line:
                domain, language = line.split("=", 1)
                domain = domain.strip()
                language = language.strip()
                overrides.append((domain, language))

        if not overrides:
            print("No valid overrides found.")
            return

        # Find longest domain for formatting
        max_domain_len = max(len(d) for d, _ in overrides)

        for domain, language in overrides:
            print(f"{domain:<{max_domain_len + 5}} → {language}")

        print()
        print(f"Total: {len(overrides)} override(s)")
        print()

    except IOError as e:
        print(f"Error reading language overrides: {e}")


def add_language_override() -> bool:
    """
    Add a language override for a feed.

    Returns:
        True if override was added, False otherwise
    """
    print_section("Add Language Override")

    print("Enter the domain or URL for the feed.")
    print("Examples: macitynet.it, feedburner.com/psblog, https://9to5mac.com/feed")
    print()

    domain = get_input("Enter domain or URL")

    if not domain:
        print("No domain provided.")
        return False

    # Clean up the domain (extract domain from URL if needed)
    from urllib.parse import urlparse

    try:
        parsed = urlparse(domain if "://" in domain else f"https://{domain}")
        # Keep the full path for feeds like feedburner.com/psblog
        if parsed.path and parsed.path != "/":
            domain_key = f"{parsed.netloc}{parsed.path}".rstrip("/")
        else:
            domain_key = parsed.netloc
    except Exception:
        domain_key = domain

    print()
    print(
        "Common languages: English, Italian, Spanish, French, German, Chinese, Japanese"
    )
    print("You can enter any language name.")
    print()

    language = get_input("Enter language")

    if not language:
        print("No language provided.")
        return False

    # Capitalize first letter for consistency
    language = language.strip().capitalize()

    # Check if override already exists and handle replacement
    try:
        existing_overrides = {}
        other_lines = []

        if LANGUAGE_OVERRIDE_FILE.exists():
            with open(LANGUAGE_OVERRIDE_FILE, "r") as f:
                for line in f:
                    stripped = line.strip()
                    if stripped and not stripped.startswith("#") and "=" in stripped:
                        d, l = stripped.split("=", 1)
                        d = d.strip()
                        existing_overrides[d] = l.strip()
                    else:
                        # Preserve comments and blank lines
                        other_lines.append(line)

        if domain_key in existing_overrides:
            print(
                f"\nOverride already exists: {domain_key} → {existing_overrides[domain_key]}"
            )
            if not get_yes_no("Replace with new language?", default=False):
                return False
            # Update the override
            existing_overrides[domain_key] = language
        else:
            # Add new override
            existing_overrides[domain_key] = language

        # Write all overrides back
        with open(LANGUAGE_OVERRIDE_FILE, "w") as f:
            # Write comments and blank lines first
            for line in other_lines:
                f.write(line)

            # Write all overrides
            for domain, lang in existing_overrides.items():
                f.write(f"{domain} = {lang}\n")

        print(f"\nLanguage override added: {domain_key} → {language}")
        return True

    except IOError as e:
        print(f"Error writing language override: {e}")
        return False


def remove_language_override() -> bool:
    """
    Remove a language override.

    Returns:
        True if override was removed, False otherwise
    """
    print_section("Remove Language Override")

    if not LANGUAGE_OVERRIDE_FILE.exists():
        print("No language overrides configured.")
        return False

    try:
        # Read all overrides
        with open(LANGUAGE_OVERRIDE_FILE, "r") as f:
            lines = f.readlines()

        # Parse valid overrides
        overrides = []
        other_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                domain, language = stripped.split("=", 1)
                overrides.append((domain.strip(), language.strip()))
            else:
                # Preserve comments and blank lines
                other_lines.append(line)

        if not overrides:
            print("No language overrides configured.")
            return False

        # Display overrides
        print("Current language overrides:\n")
        for i, (domain, language) in enumerate(overrides, 1):
            print(f"  [{i}] {domain} → {language}")
        print()

        # Get selection
        response = input(
            f"Select override to remove [1-{len(overrides)}, or 'c' to cancel]: "
        ).strip()

        if response.lower() == "c":
            return False

        try:
            index = int(response) - 1
            if 0 <= index < len(overrides):
                removed_domain, removed_language = overrides[index]

                # Remove the selected override
                overrides.pop(index)

                # Write back (comments first, then overrides)
                with open(LANGUAGE_OVERRIDE_FILE, "w") as f:
                    # Write comments and blank lines
                    for line in other_lines:
                        f.write(line)

                    # Write remaining overrides
                    for domain, language in overrides:
                        f.write(f"{domain} = {language}\n")

                print(
                    f"\nLanguage override removed: {removed_domain} → {removed_language}"
                )
                return True
            else:
                print(f"Please enter a number between 1 and {len(overrides)}")
                return False

        except ValueError:
            print("Invalid input.")
            return False

    except IOError as e:
        print(f"Error updating language overrides: {e}")
        return False


def clear_language_cache() -> bool:
    """
    Clear the language detection cache.

    Returns:
        True if cache was cleared, False otherwise
    """
    print_section("Clear Language Cache")

    if not LANGUAGE_CACHE_FILE.exists():
        print("Language cache does not exist.")
        return False

    print("This will force all feed languages to be re-detected on the next run.")
    print()

    if not get_yes_no("Are you sure?", default=False):
        return False

    try:
        LANGUAGE_CACHE_FILE.unlink()
        print("\nLanguage cache cleared successfully.")
        print("Languages will be re-detected on next run.")
        return True

    except IOError as e:
        print(f"Error clearing language cache: {e}")
        return False


def test_ai_connection(config: Dict):
    """Test connection to configured AI provider."""
    print_section("Test AI Connection")

    provider = config.get("ai_provider", "ollama")
    print(f"Testing connection to {AI_PROVIDERS[provider]['name']}...\n")

    try:
        if provider == "ollama":
            url = config.get("ollama_base_url", "http://localhost:11434")
            if test_ollama_connection(url):
                print("Connection successful!")
                inspector = OllamaInspector(url)
                models = inspector.list_models()
                print(f"\nAvailable models: {', '.join(models)}")
            else:
                print("Connection failed!")

        elif provider == "lm_studio":
            url = config.get("lm_studio_base_url", "http://localhost:1234")
            if test_lm_studio_connection(url):
                print("Connection successful!")
                models = get_lm_studio_models(url)
                print(
                    f"\nAvailable models: {', '.join([m.get('id', '') for m in models])}"
                )
            else:
                print("Connection failed!")

        else:
            # Cloud providers
            api_key = config.get(f"{provider}_api_key", "")
            if api_key:
                print(f"API key configured: {api_key[:8]}...")
                print(
                    "Note: Cannot test cloud provider connection without making an API call."
                )
            else:
                print("No API key configured!")

    except Exception as e:
        print(f"Error testing connection: {e}")


def display_config_summary(config: Dict):
    """Display a summary of current configuration."""
    print_header("Current Configuration")

    provider = config.get("ai_provider", "unknown")
    provider_info = AI_PROVIDERS.get(provider, {"name": provider})

    print(f"AI Provider: {provider_info['name']}")

    if provider == "ollama":
        print(f"Server URL: {config.get('ollama_base_url', 'Not configured')}")
    elif provider == "lm_studio":
        print(f"Server URL: {config.get('lm_studio_base_url', 'Not configured')}")
    else:
        api_key = config.get(f"{provider}_api_key", "")
        if api_key:
            print(f"API Key: {api_key[:8]}... (configured)")
        else:
            print("API Key: Not configured")

    print(f"Text Model: {config.get('text_model', 'Not configured')}")
    print(f"Vision Model: {config.get('vision_model', 'Not configured (optional)')}")
    print(f"Request Timeout: {config.get('request_timeout', 30)}s "
          f"(AI generation: {config.get('request_timeout', 30) * 3}s)")
    think_val = config.get("text_think")
    ctx_val = config.get("text_num_ctx")
    opts = []
    if think_val is not None:
        opts.append(f"think={'on' if think_val else 'off'}")
    if ctx_val:
        opts.append(f"ctx={ctx_val}")
    print(f"Model Options: {', '.join(opts) if opts else '(model defaults)'}")
    decision_model = config.get("decision_model") or ""
    decision_url = config.get("decision_base_url") or ""
    if decision_model:
        drop = config.get("decision_ad_drop_threshold")
        drop_str = f", drop >= {float(drop):.2f}" if drop is not None else ""
        print(f"Decision Model: {decision_model}"
              + (f" @ {decision_url}" if decision_url else " @ main server")
              + drop_str)
    else:
        print("Decision Model: (disabled)")

    feed_count = len(config.get("rss_feeds", []))
    print(f"RSS Feeds: {feed_count} configured")
    print()


def get_update_status():
    """
    Non-interactive update check usable at any time.

    Compares local HEAD against origin/master and reports how far behind
    it is. Never prompts, never exits - suitable for calling at app launch.

    Returns:
        dict with keys:
            - 'status': 'up-to-date', 'behind', 'dirty', or 'unavailable'
            - 'behind_count': int (0 when not behind)
            - 'new_commits': list of 'hash message' strings (empty when none)
    """
    status = {
        "status": "unavailable",
        "behind_count": 0,
        "new_commits": [],
    }

    # Step 1: Verify we're in a git repository
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode != 0:
            return status
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return status

    # Step 2: Fetch latest changes from remote
    try:
        result = subprocess.run(
            ["git", "fetch", "origin"], capture_output=True, text=True, timeout=10
        )
        if result.returncode != 0:
            return status
    except subprocess.TimeoutExpired:
        return status

    # Step 3: Check how many commits we are behind
    try:
        result = subprocess.run(
            ["git", "rev-list", "--count", "HEAD..origin/master"],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode != 0:
            return status
        behind_count = int(result.stdout.strip())
    except (subprocess.TimeoutExpired, ValueError):
        return status

    if behind_count == 0:
        status["status"] = "up-to-date"
        return status

    status["status"] = "behind"
    status["behind_count"] = behind_count

    # Step 4: Collect commit subjects (for the log / banner)
    try:
        result = subprocess.run(
            ["git", "log", "--oneline", f"-{behind_count}", "HEAD..origin/master"],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0 and result.stdout.strip():
            status["new_commits"] = result.stdout.strip().split("\n")
    except (subprocess.TimeoutExpired, Exception):
        pass

    return status


def check_for_updates():
    """
    Check for updates by comparing local and remote git repositories.
    Offers to pull updates if behind the remote master branch.
    """
    print_section("Check for Updates")
    status = get_update_status()

    if status["status"] == "unavailable":
        print(
            "Cannot check for updates (not a git repo, no remote, "
            "git missing, or no network)."
        )
        return

    if status["status"] == "up-to-date":
        print("You are up to date! No new updates available.")
        return

    print(f"You are {status['behind_count']} commit(s) behind origin/master.\n")

    if status["new_commits"]:
        print("New changes:")
        for line in status["new_commits"]:
            print(f"  {line}")
        print()

    # Step 5: Offer to pull
    if not get_yes_no("Do you want to update now?", default=True):
        print("\nUpdate skipped. You can update later from this menu.")
        return

    print("\nPulling updates...")
    try:
        result = subprocess.run(
            ["git", "pull", "origin", "master"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            print("Update successful!")
            if result.stdout.strip():
                print(result.stdout.strip())
        else:
            stderr = result.stderr.strip()
            stdout = result.stdout.strip()
            if "CONFLICT" in stdout or "CONFLICT" in stderr:
                print("Update failed due to merge conflicts.")
                print("You have local changes that conflict with the update.")
                print("\nTo resolve manually:")
                print("  1. Run: git status  (to see conflicted files)")
                print("  2. Edit the conflicted files to resolve conflicts")
                print("  3. Run: git add <resolved files>")
                print("  4. Run: git commit")
                print("\nOr to discard local changes and force update:")
                print("  git reset --hard origin/master")
            elif "uncommitted changes" in stderr or "local changes" in stderr:
                print("Update failed: you have uncommitted local changes.")
                print("Please commit or stash your changes first:")
                print("  git stash        (to temporarily save changes)")
                print("  git pull origin master")
                print("  git stash pop    (to restore your changes)")
            else:
                print(f"Update failed: {stderr or stdout}")
    except subprocess.TimeoutExpired:
        print(
            "Update timed out. Please try again or run 'git pull origin master' manually."
        )


def _probe_decision_model(server, model_name):
    """
    Validate a decision model against the /v1/systemone endpoint.

    Args:
        server: Ollama base URL (local or ollama.com)
        model_name: Model name to validate

    Returns:
        Tuple of (ok, error_message)
    """
    import json as _json
    import urllib.request
    import urllib.error

    endpoint = f"{server.rstrip('/')}/v1/systemone"
    try:
        probe_req = urllib.request.Request(
            endpoint,
            data=_json.dumps({
                "model": model_name,
                "state": "probe",
                "questions": {"ok": {"type": "noul", "instructions": "ok?"}},
            }).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(probe_req, timeout=15) as resp:
            data = _json.loads(resp.read().decode())
        if isinstance(data, dict) and "answers" in data:
            return True, None
        return False, "Unexpected response from /v1/systemone"
    except urllib.error.HTTPError as e:
        return False, (
            f"HTTP {e.code} (is this a decision model? plain generative models "
            f"and mistyped names return errors here)"
        )
    except Exception as e:
        return False, str(e)


def select_decision_model(config):
    """
    Interactive decision-model selection for the two-stage pre-filter.

    Asks which Ollama server should run the decider (default: the main
    server), lists that server's models (numbered picker, consistent with the
    text/vision selectors) so the user cannot typo, then validates the choice
    with a live /v1/systemone probe.

    A separate decision server lets the (tiny, latency-bound) decider run on
    a fast machine while the generative model stays wherever it is.

    Args:
        config: Configuration dictionary

    Returns:
        dict with 'model' and 'base_url' (empty base_url = same as main),
        {'model': 'off'} to disable, or None on failure
    """
    current = config.get("decision_model") or ""
    current_url = config.get("decision_base_url") or ""
    print(f"\nCurrent decision model: {current or '(disabled)'}")
    if current_url:
        print(f"Current decision server: {current_url}")
    print("\nA decision model (nimble, clef, clef-flash, d1k32, d1, ...) produces")
    print("clickbait/ad verdicts as direct probabilities via Ollama's")
    print("/v1/systemone endpoint (Ollama >= 0.35.1), instead of asking the")
    print("main generative model for verdicts in its JSON.")

    provider = config.get("ai_provider", "ollama")
    main_server = config.get("ollama_base_url") or "http://localhost:11434"

    # Which server runs the decider? (A fast box keeps the slow one free.)
    print(f"\nThe decider is tiny but answers one request per article; on a slow")
    print(f"machine that adds up. You can run it on a different Ollama server.")
    decision_url = get_input(
        "Decision server URL (blank = same as main server)",
        default=current_url or "",
    ).strip()

    # Normalize: blank means "use the main server"
    if decision_url and not decision_url.startswith(("http://", "https://")):
        decision_url = f"http://{decision_url}"
    probe_server = decision_url or main_server

    server = None
    if probe_server:
        server = probe_server

    selected = None

    if server:
        # Grab the list from the decision server - no typos possible
        inspector = OllamaInspector(server)
        models = inspector.list_models()

        if models and isinstance(models, list):
            # Order decision-family models first so they're easy to spot,
            # without hiding anything from the list
            def _is_decision_family(name):
                lowered = name.lower()
                return any(k in lowered for k in ("nimble", "clef", "tev", "d1k"))

            sorted_models = sorted(models, key=lambda m: (0 if _is_decision_family(m) else 1, m))

            print(f"\nAvailable models on {server} (decision-family models first):\n")
            for i, name in enumerate(sorted_models, 1):
                marker = " <- decision model family" if _is_decision_family(name) else ""
                current_marker = " [current]" if name == current else ""
                print(f"  [{i}] {name}{marker}{current_marker}")
            print(f"  [off] Disable decision stage (verdicts from the main model's JSON)")
            print()

            while True:
                raw = get_input(
                    "Select decision model [number or 'off']",
                    default=(
                        str(sorted_models.index(current) + 1)
                        if current in sorted_models
                        else "off"
                    ),
                ).strip()

                if raw.lower() in ("off", "none", "disabled"):
                    selected = "off"
                    break
                try:
                    index = int(raw) - 1
                    if 0 <= index < len(sorted_models):
                        selected = sorted_models[index]
                        break
                    print(f"Please enter a number between 1 and {len(sorted_models)}, or 'off'")
                except ValueError:
                    print(f"Please enter a number between 1 and {len(sorted_models)}, or 'off'")
        else:
            print("\nCould not list models from the server - falling back to manual entry.")
            manual = get_input("Enter decision model name (or 'off' to disable)", default=current or "off")
            selected = "off" if manual.lower() in ("off", "none", "disabled", "") else manual
    else:
        # Non-listable providers: manual entry, same as before
        selected = get_input(
            f"Enter decision model name for {provider} (or 'off' to disable)",
            default=current or "off",
        ).strip()
        if selected.lower() in ("none", "disabled", ""):
            selected = "off"

    if not selected:
        selected = "off"

    if selected == "off":
        if current:
            print("\nDecision stage disabled - verdicts come from the main model's JSON.")
        else:
            print("\nDecision stage stays disabled.")
        return {"model": "off"}

    # Validate with a live probe (guards against picking a generative model
    # and confirms the decision server can actually run it)
    ok, error = _probe_decision_model(probe_server, selected)
    if ok:
        print(f"\nProbe OK - '{selected}' @ {probe_server} answered a systemone request.")
    else:
        print(f"\nProbe failed on {probe_server}: {error}")
        if not get_yes_no("Save anyway?", default=False):
            return None
        print(f"Saved '{selected}' untested - it will fail gracefully at runtime if invalid.")

    # Drop threshold: lower = more ads dropped early (fewer summaries), but a
    # false drop hides a real article. Default 0.90; raise toward 0.97 if the
    # pre-filtered section shows real articles.
    current_drop = config.get("decision_ad_drop_threshold")
    current_drop_str = f"{current_drop}" if current_drop is not None else "0.90"
    print("\nDrop threshold: articles with ad probability at or above this are")
    print("skipped entirely (0.90 = default). Raise toward 0.97 if the")
    print("pre-filtered section ever shows real articles - a false drop hides")
    print("a real article, a missed drop only costs one unnecessary summary.")
    drop_raw = get_input(
        "Drop threshold (0.5-1.0, higher = more conservative)",
        default=current_drop_str,
    ).strip()
    try:
        drop_threshold = float(drop_raw)
        if not (0.5 <= drop_threshold <= 1.0):
            raise ValueError
        result = {"model": selected, "base_url": decision_url,
                  "drop_threshold": drop_threshold}
        print(f"Drop threshold: {drop_threshold:.2f}")
        return result
    except ValueError:
        print(f"Invalid threshold '{drop_raw}' - keeping the current/default value.")
        return {"model": selected, "base_url": decision_url, "drop_threshold": None}


def _run_decision_model_option(config):
    """Handler for wizard option [16]; saves the selection."""
    result = select_decision_model(config)
    if result is None:
        return
    selection = result["model"]
    if selection == "off":
        config["decision_model"] = ""
        save_config(config)
        print("Decision stage disabled.")
        return
    config["decision_model"] = selection
    # Empty base_url = same server as the main provider
    config["decision_base_url"] = result.get("base_url", "")
    if result.get("drop_threshold") is not None:
        config["decision_ad_drop_threshold"] = result["drop_threshold"]
    save_config(config)
    where = result.get("base_url") or "the main server"
    threshold = config.get("decision_ad_drop_threshold", "default")
    print(f"Decision model set to '{selection}' @ {where} - two-stage verdicts enabled!")
    print(f"Drop threshold: {threshold}")


def _run_model_options_option(config):
    """
    Handler for wizard option [17]: thinking control and context window cap.

    Both are optional and only affect Ollama generation calls; if the model
    rejects them the pipeline retries without them automatically.
    """
    print("\nModel options (optional, applied to Ollama generation calls):")

    # Thinking output
    current_think = config.get("text_think")
    if current_think is None:
        think_state = "model default"
    elif current_think:
        think_state = "enabled/forced on"
    else:
        think_state = "disabled (think=false)"

    print(f"\nThinking output: {think_state}")
    print("Disabling thinking can cut response time and tokens on models that")
    print("emit chain-of-thought (Qwen3, Ornith, Nemotron...). Models that don't")
    print("support the flag simply behave normally.")
    if get_yes_no("Disable thinking output? (n = keep model default)", default=False):
        config["text_think"] = False
        print("Thinking disabled (text_think = false).")
    else:
        if config.pop("text_think", None) is not None:
            print("Thinking: reverted to model default.")
        else:
            print("Thinking: unchanged (model default).")

    # Context window cap
    current_ctx = config.get("text_num_ctx")
    print(f"\nContext window: {current_ctx if current_ctx else 'model default'}")
    print("Capping the context (e.g. 8192) can keep a large model fully in VRAM.")
    print("Summarization prompts need roughly 3-4k tokens; blank = model default.")
    ctx_raw = get_input(
        "Context window in tokens (blank = model default)",
        default=str(current_ctx) if current_ctx else "",
    ).strip()
    if not ctx_raw:
        if config.pop("text_num_ctx", None) is not None:
            print("Context window: reverted to model default.")
    else:
        try:
            ctx_val = int(ctx_raw)
            if ctx_val < 512:
                print("Context window must be at least 512 tokens; unchanged.")
            else:
                config["text_num_ctx"] = ctx_val
                print(f"Context window: {ctx_val} tokens.")
        except ValueError:
            print(f"Invalid number '{ctx_raw}'; unchanged.")

    save_config(config)


def interactive_menu(config: Dict):
    """
    Display interactive menu for managing configuration.

    Args:
        config: Configuration dictionary
    """
    while True:
        clear_screen()
        display_config_summary(config)

        print("Options:")
        print("  [1] Change AI provider")
        print("  [2] Change text model")
        print("  [3] Change vision model")
        print("  [4] Add RSS feed")
        print("  [5] Remove RSS feed")
        print("  [6] View all feeds")
        print("  [7] Test AI connection")
        print("  [8] Reset configuration")
        print("  [9] View language overrides")
        print(" [10] Add language override")
        print(" [11] Remove language override")
        print(" [12] Clear language cache")
        print(" [13] Check for updates")
        print(" [14] Toggle ad detection")
        print(" [15] Set request timeout")
        print(" [16] Set decision model (two-stage verdicts)")
        print(" [17] Model options (thinking / context window)")
        print(" [18] Exit")
        print()

        choice = input("Select option [1-18]: ").strip()

        if choice == "1":
            # Change AI provider (requires full reconfiguration)
            print("\nChanging AI provider requires full reconfiguration.")
            if get_yes_no("Continue?", default=False):
                new_config = select_ai_provider()
                if new_config:
                    # Preserve RSS feeds
                    new_config["rss_feeds"] = config.get("rss_feeds", [])
                    new_config["first_run_complete"] = True
                    config.clear()
                    config.update(new_config)
                    save_config(config)
                    print("\nConfiguration updated!")
                    input("Press Enter to continue...")

        elif choice == "2":
            # Change text model
            provider = config.get("ai_provider", "ollama")

            if provider == "ollama":
                inspector = OllamaInspector(
                    config.get("ollama_base_url", "http://localhost:11434")
                )
                model = select_ollama_model(inspector, "text")
                if model:
                    config["text_model"] = model
                    save_config(config)
                    print("\nText model updated!")
                    input("Press Enter to continue...")

            elif provider == "lm_studio":
                model = select_lm_studio_model(
                    config.get("lm_studio_base_url", "http://localhost:1234")
                )
                if model:
                    config["text_model"] = model
                    config["vision_model"] = model  # LM Studio uses same model
                    save_config(config)
                    print("\nModel updated!")
                    input("Press Enter to continue...")

            else:
                print("\nManual model configuration for cloud providers:")
                model = get_input(
                    "Enter text model name", default=config.get("text_model", "")
                )
                if model:
                    config["text_model"] = model
                    save_config(config)
                    print("\nText model updated!")
                    input("Press Enter to continue...")

        elif choice == "3":
            # Change vision model
            provider = config.get("ai_provider", "ollama")

            if provider == "ollama":
                inspector = OllamaInspector(
                    config.get("ollama_base_url", "http://localhost:11434")
                )
                model = select_ollama_model(inspector, "vision")
                if model:
                    config["vision_model"] = model
                    save_config(config)
                    print("\nVision model updated!")
                elif model is None:
                    # User chose to skip
                    config["vision_model"] = None
                    save_config(config)
                    print("\nVision model cleared!")
                input("Press Enter to continue...")

            elif provider == "lm_studio":
                print("\nLM Studio uses the same model for text and vision.")
                print("Please use option [2] to change the model.")
                input("Press Enter to continue...")

            else:
                print("\nManual vision model configuration:")
                model = get_input(
                    "Enter vision model name", default=config.get("vision_model", "")
                )
                if model:
                    config["vision_model"] = model
                    save_config(config)
                    print("\nVision model updated!")
                    input("Press Enter to continue...")

        elif choice == "4":
            # Add RSS feed
            if add_rss_feed(config):
                save_config(config)
            input("Press Enter to continue...")

        elif choice == "5":
            # Remove RSS feed
            if remove_rss_feed(config):
                save_config(config)
            input("Press Enter to continue...")

        elif choice == "6":
            # View all feeds
            view_all_feeds(config)
            input("Press Enter to continue...")

        elif choice == "7":
            # Test AI connection
            test_ai_connection(config)
            input("Press Enter to continue...")

        elif choice == "8":
            # Reset configuration
            print("\nThis will delete your current configuration.")
            if get_yes_no("Are you sure?", default=False):
                if CONFIG_FILE.exists():
                    CONFIG_FILE.unlink()
                print("\nConfiguration reset! You will need to run setup again.")
                input("Press Enter to exit...")
                break

        elif choice == "9":
            # View language overrides
            view_language_overrides()
            input("Press Enter to continue...")

        elif choice == "10":
            # Add language override
            add_language_override()
            input("Press Enter to continue...")

        elif choice == "11":
            # Remove language override
            remove_language_override()
            input("Press Enter to continue...")

        elif choice == "12":
            # Clear language cache
            clear_language_cache()
            input("Press Enter to continue...")

        elif choice == "13":
            # Check for updates
            check_for_updates()
            input("Press Enter to continue...")

        elif choice == "14":
            # Toggle ad detection
            current_setting = config.get("enable_ad_detection", True)
            status = "enabled" if current_setting else "disabled"
            print(f"\nAd detection is currently {status}.")
            print(
                "When enabled, the AI will attempt to detect advertisements and sponsored content."
            )
            print("Note: This feature can be overly sensitive with some models.")
            new_setting = get_yes_no(
                "Enable ad detection?"
                if not current_setting
                else "Disable ad detection?",
                default=not current_setting,
            )
            config["enable_ad_detection"] = new_setting
            save_config(config)
            print(f"\nAd detection {'enabled' if new_setting else 'disabled'}!")
            input("Press Enter to continue...")

        elif choice == "15":
            # Set request timeout
            current = config.get("request_timeout", 30)
            print(f"\nCurrent request timeout: {current}s "
                  f"(AI generation calls use 3x = {current * 3}s)")
            print("Raise this for large/slow local models (e.g. 300 for 27B models).")
            print("Lower it for fast cloud APIs to fail faster on outages.")
            response = get_input(
                "Enter timeout in seconds",
                default=str(current),
            )
            try:
                new_timeout = int(response)
                if new_timeout <= 0:
                    print("Timeout must be a positive number of seconds.")
                else:
                    config["request_timeout"] = new_timeout
                    save_config(config)
                    print(f"\nRequest timeout set to {new_timeout}s "
                          f"(AI generation: {new_timeout * 3}s)!")
            except ValueError:
                print(f"Invalid number: {response}")
            input("Press Enter to continue...")

        elif choice == "16":
            # Set decision model (two-stage verdicts) - picker + probe
            _run_decision_model_option(config)
            input("Press Enter to continue...")

        elif choice == "17":
            # Model options: thinking control and context window cap
            _run_model_options_option(config)
            input("Press Enter to continue...")

        elif choice == "18":
            # Exit
            print("\nExiting configuration wizard.")
            break

        else:
            print("\nInvalid option. Please select 1-18.")
            input("Press Enter to continue...")


def first_run_setup() -> Optional[Dict]:
    """
    Run first-time setup wizard.

    Returns:
        Configuration dictionary or None if setup was cancelled
    """
    clear_screen()
    print_header("RSS Feed Processor - First Run Setup")

    print("Welcome to the RSS Feed Processor configuration wizard!")
    print()
    print("This tool will help you set up:")
    print("  - AI provider for article summarization")
    print("  - Text and vision models")
    print("  - RSS feed sources")
    print()

    if not get_yes_no("Ready to begin setup?", default=True):
        print("\nSetup cancelled.")
        return None

    # Select and configure AI provider
    config = select_ai_provider()

    if not config:
        print("\nSetup cancelled.")
        return None

    # Add RSS feeds
    print_section("RSS Feed Configuration")
    print("You need to add at least one RSS feed to get started.")
    print()

    config["rss_feeds"] = []

    while True:
        if add_rss_feed(config):
            if len(config["rss_feeds"]) >= 1:
                if not get_yes_no("\nAdd another feed?", default=True):
                    break
        else:
            if len(config["rss_feeds"]) == 0:
                print("\nYou must add at least one feed to continue.")
            else:
                break

    # Mark first run as complete
    config["first_run_complete"] = True

    # Feature toggles - set defaults
    config["enable_ad_detection"] = True  # Ad detection enabled by default
    config["request_timeout"] = 30  # Seconds; AI generation uses 3x this value
    config["decision_model"] = ""  # Disabled: verdicts from the main model's JSON
    config["decision_base_url"] = ""  # Empty: decider runs on the main server
    config["decision_ad_drop_threshold"] = 0.9  # Ads dropped pre-filter; raise to 0.97 if too aggressive
    # Optional Ollama generation options (unset = model defaults):
    #   config["text_think"] = False    # disable thinking output
    #   config["text_num_ctx"] = 8192   # cap context window

    # Save configuration
    if save_config(config):
        print_section("Setup Complete")
        print("Configuration saved successfully!")
        print()
        print("You can now run the RSS Feed Processor with:")
        print("  python -m src.main")
        print()
        print("To modify your configuration later, run:")
        print("  python -m src.utils.config_wizard")
        print()
        return config
    else:
        print("\nFailed to save configuration.")
        return None


def main():
    """Main entry point for configuration wizard."""
    try:
        # Check if configuration exists
        config = load_config()

        if config and config.get("first_run_complete"):
            # Existing configuration - show menu
            interactive_menu(config)
        else:
            # First run - run setup wizard
            config = first_run_setup()

            if config:
                input("\nPress Enter to continue...")

    except KeyboardInterrupt:
        print("\n\nSetup interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
