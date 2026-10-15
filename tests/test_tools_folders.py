import json

import httpx
import respx
from mcp.server.mcpserver import MCPServer

from infisical_mcp.client import InfisicalClient
from infisical_mcp.config import Config
from infisical_mcp.registry import ToolRegistry
from infisical_mcp.tools import folders

HOST = "https://app.infisical.com"


def make_registry(mode="write"):
    config = Config.from_env(
        {
            "INFISICAL_AUTH_METHOD": "access-token",
            "INFISICAL_TOKEN": "st.abc",
            "INFISICAL_MCP_MODE": mode,
            "INFISICAL_MCP_TOOLSETS": "secrets",
        }
    )
    registry = ToolRegistry(MCPServer("test"), InfisicalClient(config), config)
    folders.register(registry)
    return registry


def tool(registry, name):
    return registry.handler(name)


def test_read_only_mode_keeps_just_the_reads():
    names = set(make_registry(mode="read-only").registered_names())
    assert names == {
        "list-folders",
        "get-folder",
        "list-secret-imports",
        "list-project-tags",
        "get-project-tag-by-slug",
    }


def test_every_folder_import_and_tag_write_is_available_in_write_mode():
    registry = make_registry(mode="write")
    assert set(registry.registered_names()) == {spec.name for spec in registry.specs}


@respx.mock
async def test_batch_folder_update_accepts_models_and_dicts_without_nulls():
    route = respx.patch(f"{HOST}/api/v2/folders/batch").mock(return_value=httpx.Response(200, json={"folders": []}))
    registry = make_registry()
    await tool(registry, "update-folders-batch")(
        projectId="p1",
        folders=[
            folders.FolderUpdate(id="f1", environment="prod", name="billing"),
            {"id": "f2", "environment": "dev", "name": "ops", "description": "team"},
        ],
    )
    assert json.loads(route.calls[0].request.content) == {
        "projectId": "p1",
        "folders": [
            {"id": "f1", "environment": "prod", "name": "billing", "path": "/"},
            {"id": "f2", "environment": "dev", "name": "ops", "description": "team"},
        ],
    }


@respx.mock
async def test_update_secret_import_sends_only_the_supplied_import_fields():
    route = respx.patch(f"{HOST}/api/v2/secret-imports/si1").mock(
        return_value=httpx.Response(200, json={"secretImport": {}})
    )
    registry = make_registry()
    await tool(registry, "update-secret-import")(projectId="p1", environment="prod", secretImportId="si1", position=2)
    body = json.loads(route.calls[0].request.content)
    assert body == {"projectId": "p1", "environment": "prod", "path": "/", "import": {"position": 2}}


@respx.mock
async def test_list_folders_sends_the_required_query_parameters():
    route = respx.get(f"{HOST}/api/v2/folders").mock(return_value=httpx.Response(200, json={"folders": []}))
    registry = make_registry()
    await tool(registry, "list-folders")(projectId="p1", environment="prod")

    query = route.calls[0].request.url.params
    assert query["projectId"] == "p1"
    assert query["environment"] == "prod"
    assert query["path"] == "/"


@respx.mock
async def test_create_folder_posts_the_folder_body():
    route = respx.post(f"{HOST}/api/v2/folders").mock(return_value=httpx.Response(200, json={"folder": {"id": "f1"}}))
    registry = make_registry()
    await tool(registry, "create-folder")(projectId="p1", environment="prod", name="billing", description="svc")
    body = json.loads(route.calls[0].request.content)
    assert body == {
        "projectId": "p1",
        "environment": "prod",
        "name": "billing",
        "path": "/",
        "description": "svc",
    }


@respx.mock
async def test_delete_folder_can_force():
    route = respx.delete(f"{HOST}/api/v2/folders/billing").mock(return_value=httpx.Response(200, json={"folder": {}}))
    registry = make_registry()
    await tool(registry, "delete-folder")(
        projectId="p1", environment="prod", folderIdOrName="billing", forceDelete=True
    )
    assert json.loads(route.calls[0].request.content)["forceDelete"] is True


@respx.mock
async def test_create_secret_import_wraps_the_reserved_import_field():
    route = respx.post(f"{HOST}/api/v2/secret-imports").mock(
        return_value=httpx.Response(200, json={"secretImport": {}})
    )
    registry = make_registry()
    await tool(registry, "create-secret-import")(
        projectId="p1",
        environment="prod",
        importFromEnvironment="staging",
        importFromPath="/shared",
    )
    body = json.loads(route.calls[0].request.content)
    assert body["import"] == {"environment": "staging", "path": "/shared"}


@respx.mock
async def test_create_project_tag_requires_a_colour():
    route = respx.post(f"{HOST}/api/v1/projects/p1/tags").mock(
        return_value=httpx.Response(200, json={"workspaceTag": {}})
    )
    registry = make_registry()
    await tool(registry, "create-project-tag")(projectId="p1", slug="team-a", color="#ff0000")
    assert json.loads(route.calls[0].request.content) == {
        "slug": "team-a",
        "color": "#ff0000",
    }


@respx.mock
async def test_delete_project_tag_uses_the_tag_id_path():
    route = respx.delete(f"{HOST}/api/v1/projects/p1/tags/t1").mock(
        return_value=httpx.Response(200, json={"workspaceTag": {}})
    )
    registry = make_registry()
    await tool(registry, "delete-project-tag")(projectId="p1", tagId="t1")
    assert route.call_count == 1


@respx.mock
async def test_list_secret_imports_sends_query_parameters():
    route = respx.get(f"{HOST}/api/v2/secret-imports").mock(
        return_value=httpx.Response(200, json={"secretImports": []})
    )
    registry = make_registry()
    await tool(registry, "list-secret-imports")(projectId="p1", environment="prod")

    query = route.calls[0].request.url.params
    assert query["projectId"] == "p1"
    assert query["environment"] == "prod"
    assert query["path"] == "/"


@respx.mock
async def test_update_folder_posts_the_updated_body():
    route = respx.patch(f"{HOST}/api/v2/folders/f1").mock(
        return_value=httpx.Response(200, json={"folder": {"id": "f1"}})
    )
    registry = make_registry()
    await tool(registry, "update-folder")(projectId="p1", environment="prod", folderId="f1", name="updated-name")
    body = json.loads(route.calls[0].request.content)
    assert body == {
        "projectId": "p1",
        "environment": "prod",
        "name": "updated-name",
        "path": "/",
    }


@respx.mock
async def test_delete_secret_import_posts_query_parameters():
    route = respx.delete(f"{HOST}/api/v2/secret-imports/si1").mock(
        return_value=httpx.Response(200, json={"secretImport": {}})
    )
    registry = make_registry()
    await tool(registry, "delete-secret-import")(projectId="p1", environment="prod", secretImportId="si1")
    body = json.loads(route.calls[0].request.content)
    assert body == {"projectId": "p1", "environment": "prod", "path": "/"}


@respx.mock
async def test_list_project_tags_uses_project_id_path():
    route = respx.get(f"{HOST}/api/v1/projects/p1/tags").mock(
        return_value=httpx.Response(200, json={"workspaceTags": []})
    )
    registry = make_registry()
    await tool(registry, "list-project-tags")(projectId="p1")
    assert route.call_count == 1
