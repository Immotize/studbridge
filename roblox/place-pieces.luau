--!strict
-- SPDX-License-Identifier: MIT  (see LICENSE in this folder)
-- studbridge: put imported pieces back where they sat in Blender.
--
-- 1. Import every FBX from the export folder with File > Import 3D.
-- 2. Paste the contents of <name>.placement.json into PLACEMENT_JSON below.
-- 3. Select the imported models in the Explorer (nothing else is touched).
-- 4. Run in Edit mode from the Command Bar.
--
-- Each piece is found by name among the selected instances, anchored, given an upright bottom-centre pivot, moved into
-- place and parented under TARGET_PATH. Running it again is safe, and it is one undo step.

local PLACEMENT_JSON = [==[
PASTE_JSON_HERE
]==]
local TARGET_PATH = { "Map", "Imported" } -- under Workspace, created if missing
local OFFSET = Vector3.new(0, 0, 0) -- move the whole batch
local YAW_DEGREES = 0 -- set to 180 if your test arrow points the wrong way
local DECORATION_COLLISION = Enum.CollisionFidelity.Box -- names containing _Col or _Solid keep their own

local ChangeHistoryService = game:GetService("ChangeHistoryService")
local HttpService = game:GetService("HttpService")
local Selection = game:GetService("Selection")

type Piece = { name: string, position: { number }, size: { number } }

local data = HttpService:JSONDecode(PLACEMENT_JSON) :: { version: number, pieces: { Piece } }
assert(data.version == 1, "this script reads placement version 1")

local target: Instance = workspace
for _, name in TARGET_PATH do
	local child = target:FindFirstChild(name)
	if not child then
		local folder = Instance.new("Folder")
		folder.Name = name
		folder.Parent = target
		child = folder
	end
	target = child :: Instance
end

local selected = Selection:Get()
assert(#selected > 0, "studbridge: select the imported models first, so nothing else in your place can be moved")

local candidates: { Instance } = {}
local seen: { [Instance]: boolean } = {}
for _, root in selected do
	local group = root:GetDescendants()
	table.insert(group, 1, root)
	for _, instance in group do
		if not seen[instance] then
			seen[instance] = true
			table.insert(candidates, instance)
		end
	end
end

-- Every distinct import with this name: the thing to move, and the MeshPart that carries the shape.
local function findImported(name: string): { { root: Instance, part: MeshPart } }
	local matches = {}
	local taken: { [MeshPart]: boolean } = {}
	for _, instance in candidates do
		if instance.Name ~= name then
			continue
		end
		local root, part = instance, nil :: MeshPart?
		if instance:IsA("Model") then
			part = instance:FindFirstChildWhichIsA("MeshPart", true)
		elseif instance:IsA("MeshPart") then
			part = instance
			local parent = instance.Parent
			if parent and parent:IsA("Model") and parent.Name == name then
				root = parent
			end
		end
		if part and not taken[part] then
			taken[part] = true
			table.insert(matches, { root = root, part = part })
		end
	end
	return matches
end

local recording = ChangeHistoryService:TryBeginRecording("studbridge: place pieces")
local placed: { string } = {}
local missing: { string } = {}
local resized: { string } = {}

local ok, problem = pcall(function()
	for _, piece in data.pieces do
		local matches = findImported(piece.name)
		if #matches ~= 1 then
			table.insert(missing, string.format("%s (%d matches)", piece.name, #matches))
			continue
		end
		local root, part = matches[1].root, matches[1].part
		local expected = Vector3.new(piece.size[1], piece.size[2], piece.size[3])
		-- only height is compared: a yaw correction can swap X and Z
		local actual = part.Size
		if math.abs(actual.Y - expected.Y) > 0.05 then
			table.insert(resized, string.format("%s (height %.2f, expected %.2f)", piece.name, actual.Y, expected.Y))
		end
		local bottom = CFrame.new(Vector3.new(piece.position[1], piece.position[2], piece.position[3]) + OFFSET)
			* CFrame.Angles(0, math.rad(YAW_DEGREES), 0)
		part.PivotOffset = CFrame.new(0, -actual.Y / 2, 0)
		part.CFrame = bottom * CFrame.new(0, actual.Y / 2, 0)
		part.Anchored = true
		if not (string.find(piece.name, "_Col") or string.find(piece.name, "_Solid")) then
			-- not writable in every context, so a failure here must not stop the placement
			pcall(function()
				part.CollisionFidelity = DECORATION_COLLISION
			end)
		end
		if root:IsA("Model") then
			root.PrimaryPart = part
		end
		root.Parent = target
		table.insert(placed, piece.name)
	end
end)

if recording then
	ChangeHistoryService:FinishRecording(
		recording,
		if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel
	)
end
if not ok then
	error(problem, 0)
end

print(string.format("studbridge: placed %d of %d into %s", #placed, #data.pieces, target:GetFullName()))
if #missing > 0 then
	warn("studbridge: skipped, need exactly one selected import each: " .. table.concat(missing, ", "))
end
if #resized > 0 then
	warn("studbridge: wrong size after import: " .. table.concat(resized, "; "))
end
