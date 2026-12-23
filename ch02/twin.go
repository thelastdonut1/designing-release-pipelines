// Given one commit, make a different one whose ID starts with the same digits.
//
//	go run twin.go 7        needs git on the PATH; standard library only
//
// This is the search an attacker would do. It is harder than finding any matching pair, because
// the first commit is fixed: each extra digit makes it 16 times longer.
package main

import (
	"bytes"
	"crypto/sha1"
	"encoding/hex"
	"fmt"
	"os"
	"os/exec"
	"runtime"
	"strconv"
	"sync/atomic"
	"time"
)

const emptyTree = "4b825dc642cb6eb9a060e54bf8d69288fbee4904" // git's ID for an empty folder

// object returns a commit the way git hashes it: a short header, then the text.
func object(message string) []byte {
	who := "demo <demo@example.com> 1700000000 +0000"
	body := fmt.Sprintf("tree %s\nauthor %s\ncommitter %s\n\n%s\n", emptyTree, who, who, message)
	return fmt.Appendf(nil, "commit %d\x00%s", len(body), body)
}

// sameStart compares the first n hexadecimal digits.
func sameStart(a, b *[20]byte, n int) bool {
	for i := range n / 2 {
		if a[i] != b[i] {
			return false
		}
	}
	return n%2 == 0 || a[n/2]>>4 == b[n/2]>>4
}

func search(want [20]byte, digits int) (twin []byte, tries int64, spent time.Duration) {
	start, workers := time.Now(), runtime.NumCPU()
	var total atomic.Int64
	found := make(chan []byte, workers)
	for w := range workers {
		go func() {
			// Each worker owns one commit and only rewrites the counter at the end of its message.
			try := object(fmt.Sprintf("Larkspur 2.4.1, now with a back door %02d%012d", w, 0))
			last := len(try) - 2
			for n := int64(1); ; n++ {
				for i := last; ; i-- { // add one, in decimal, in place
					if try[i] != '9' {
						try[i]++
						break
					}
					try[i] = '0'
				}
				if sum := sha1.Sum(try); sameStart(&sum, &want, digits) {
					total.Add(n % 65536)
					found <- bytes.Clone(try)
					return
				}
				if n%65536 == 0 {
					total.Add(65536)
				}
			}
		}()
	}
	twin = <-found
	return twin, total.Load(), time.Since(start)
}

func main() {
	if len(os.Args) != 2 {
		fmt.Println("usage: go run twin.go DIGITS")
		os.Exit(2)
	}
	digits, err := strconv.Atoi(os.Args[1])
	if err != nil || digits < 4 || digits > 9 {
		fmt.Println("give a number of digits from 4 to 9")
		os.Exit(2)
	}
	original := object("Larkspur 2.4.1")
	want := sha1.Sum(original)
	twin, tries, spent := search(want, digits)
	fmt.Printf("%d digits: %.0f million tries in %.0f s (the average is %.0f million)\n",
		digits, float64(tries)/1e6, spent.Seconds(), float64(int64(1)<<(4*digits))/1e6)

	folder, _ := os.MkdirTemp("", "twin")
	defer os.RemoveAll(folder)
	git := func(input []byte, args ...string) string {
		cmd := exec.Command("git", args...)
		cmd.Dir, cmd.Stdin = folder, bytes.NewReader(input)
		out, _ := cmd.CombinedOutput()
		return string(out)
	}
	git(nil, "init", "-q")
	git(nil, "hash-object", "-t", "tree", "-w", "--stdin")
	for _, commit := range [][]byte{original, twin} {
		text := commit[bytes.IndexByte(commit, 0)+1:]
		stored := git(text, "hash-object", "-t", "commit", "-w", "--stdin")[:40]
		fmt.Print(stored, " ", git(nil, "log", "-1", "--format=%s", stored))
	}
	short := hex.EncodeToString(want[:])[:digits]
	fmt.Printf("$ git show %s\n%s", short, git(nil, "show", short))
}
