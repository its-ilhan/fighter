extends Node
## A connection to one other player. There are two kinds: over the same Wi-Fi (wifi_line.gd)
## and over the internet with Epic Online Services (epic_line.gd).

signal opened                              # the other player is there
signal received(bytes: PackedByteArray)
signal closed                              # the other player is gone
signal failed(why: String)                 # couldn't connect. "" when there simply is nobody

const VERSION := "1.0"        # both players need the same one. Change it with every release

var hosting := false          # true for the one who waited, false for the one who joined


## Waits for the player who types this code.
func host(_code: String) -> void:
	pass


## Looks for the player who shows this code.
func join(_code: String) -> void:
	pass


## Looks for anybody.
func quick() -> void:
	pass


## "sure" messages always arrive, and in order. The others are faster, but can get lost.
func send(_bytes: PackedByteArray, _sure := true) -> void:
	pass


func close() -> void:
	pass
