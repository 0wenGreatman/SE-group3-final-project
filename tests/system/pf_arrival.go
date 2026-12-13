// PF-01 arrival-rate driver. Session credentials enter only through stdin.
package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/httptrace"
	"net/url"
	"os"
	"regexp"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

type account struct{ ID, Token string }
type activity struct{ ID, Title string }
type task struct {
	OffsetMS        int64
	Operation       string
	Account, Target int
	Payload         json.RawMessage
}
type plan struct {
	Origin, Authorization, Marker string
	HoldMS                        int64
	Accounts                      []account
	Activities                    []activity
	Tasks                         []task
}
type sample struct {
	Operation string         `json:"operation"`
	Account   string         `json:"account"`
	Scheduled float64        `json:"scheduled"`
	Sent      *float64       `json:"sent"`
	Latency   *float64       `json:"latency"`
	HTTP      *int           `json:"http"`
	Outcome   string         `json:"outcome"`
	Response  map[string]any `json:"response"`
	Writes    int32          `json:"wire_writes"`
}
type state struct {
	ID     string
	User   struct{ ID string }
	Events []activity
}

func client() *http.Client {
	tr := http.DefaultTransport.(*http.Transport).Clone()
	tr.Proxy = nil
	tr.MaxIdleConns = 256
	tr.MaxIdleConnsPerHost = 256
	return &http.Client{
		Transport:     tr,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}
}

func seconds(ms int64) float64 { return float64(ms) / 1000 }

func probe(origin, address string, p plan, t task, c *http.Client) sample {
	actor := p.Accounts[t.Account]
	result := sample{Operation: t.Operation, Account: actor.ID, Scheduled: seconds(p.HoldMS + t.OffsetMS),
		Outcome: "transport_error", Response: map[string]any{}}
	method := http.MethodGet
	if t.Operation == "publish" {
		method = http.MethodPost
	}
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	var firstWrite atomic.Int64
	var writes atomic.Int32
	ctx = httptrace.WithClientTrace(ctx, &httptrace.ClientTrace{
		WroteRequest: func(info httptrace.WroteRequestInfo) {
			if info.Err == nil {
				firstWrite.CompareAndSwap(0, time.Now().UnixNano())
				writes.Add(1)
			}
		},
	})
	req, err := http.NewRequestWithContext(ctx, method, address, bytes.NewReader(t.Payload))
	if err != nil {
		return result
	}
	req.Header.Set("Origin", origin)
	req.Header.Set("X-JoinPal-Request", "1")
	req.Header.Set("Authorization", p.Authorization)
	if method == http.MethodPost {
		req.Header.Set("Content-Type", "application/json")
	}
	req.AddCookie(&http.Cookie{Name: "joinpal_session", Value: actor.Token})
	resp, err := c.Do(req)
	if err == nil {
		status := resp.StatusCode
		result.HTTP = &status
		if status == 200 || status == 201 {
			var doc state
			if json.NewDecoder(io.LimitReader(resp.Body, 8<<20)).Decode(&doc) == nil {
				if t.Operation == "publish" && status == 201 && doc.ID != "" {
					result.Outcome = "ok"
					result.Response["id"] = doc.ID
				} else if t.Operation != "publish" && status == 200 && doc.User.ID == actor.ID {
					target := p.Activities[t.Target]
					for _, event := range doc.Events {
						if event.ID == target.ID && (t.Operation != "search" || strings.Contains(event.Title, target.Title)) {
							if t.Operation != "list" || len(doc.Events) >= len(p.Activities) {
								result.Outcome = "ok"
							}
							break
						}
					}
				}
			}
		}
		_, _ = io.Copy(io.Discard, resp.Body)
		resp.Body.Close()
		if result.Outcome != "ok" {
			result.Outcome = "unexpected_response"
		}
	}
	if sent := firstWrite.Load(); sent != 0 {
		secondsSent := float64(sent) / 1e9
		latency := time.Since(time.Unix(0, sent)).Seconds()
		result.Sent, result.Latency = &secondsSent, &latency
	}
	result.Writes = writes.Load()
	if ctx.Err() != nil && result.Outcome != "ok" {
		result.Outcome = "timeout"
	}
	return result
}

func execute(p plan) error {
	target, err := url.Parse(p.Origin)
	scope := regexp.MustCompile(`^joinpal-final-qa-pf-[a-z][a-z0-9]{0,10}-129840803715\.asia-east1\.run\.app$`)
	calibration := target != nil && target.Hostname() == "127.0.0.1" && target.Scheme == "http"
	if err != nil || target.User != nil || target.Path != "" || target.RawQuery != "" || target.Fragment != "" ||
		(!calibration && (target.Scheme != "https" || target.Port() != "" || !scope.MatchString(target.Hostname()) ||
			!strings.HasPrefix(p.Authorization, "Bearer "))) {
		return fmt.Errorf("unrecognized isolated test origin")
	}
	if !regexp.MustCompile(`^[a-z0-9-]+$`).MatchString(p.Marker) || len(p.Accounts) != 1000 ||
		len(p.Activities) != 200 || len(p.Tasks) > 67000 {
		return fmt.Errorf("unexpected acceptance dataset")
	}
	for _, t := range p.Tasks {
		if t.Account < 0 || t.Account >= len(p.Accounts) || t.Target < 0 || t.Target >= len(p.Activities) ||
			t.OffsetMS < -60000 || t.OffsetMS >= 300000 ||
			(t.Operation != "publish" && t.Operation != "list" && t.Operation != "search" && t.Operation != "detail") {
			return fmt.Errorf("unexpected acceptance task")
		}
	}
	reader, writer := client(), client()
	results := make(chan sample, 4096)
	done := make(chan error, 1)
	go func() {
		buffer := bufio.NewWriter(os.Stdout)
		encoder := json.NewEncoder(buffer)
		var failure error
		for r := range results {
			if failure == nil {
				failure = encoder.Encode(r)
			}
		}
		if failure == nil {
			failure = buffer.Flush()
		}
		done <- failure
	}()
	slots := make(chan struct{}, 2500)
	var running sync.WaitGroup
	windowEnd := time.UnixMilli(p.HoldMS + 300000)
	for _, t := range p.Tasks {
		when := time.UnixMilli(p.HoldMS + t.OffsetMS)
		time.Sleep(time.Until(when))
		if time.Now().Before(windowEnd) {
			select {
			case slots <- struct{}{}:
				running.Add(1)
				go func(t task) {
					defer running.Done()
					defer func() { <-slots }()
					path, conn := "/api/state", reader
					if t.Operation == "publish" {
						path, conn = "/api/events", writer
					}
					results <- probe(p.Origin, p.Origin+path+"?qa_load="+p.Marker, p, t, conn)
				}(t)
				continue
			default:
			}
		}
		results <- sample{Operation: t.Operation, Account: p.Accounts[t.Account].ID, Scheduled: seconds(p.HoldMS + t.OffsetMS),
			Outcome: "not_dispatched", Response: map[string]any{}}
	}
	running.Wait()
	close(results)
	return <-done
}

// Calibration accepts only synthetic loopback traffic and never loads JoinPal data.
func calibrationServer() error {
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return err
	}
	fmt.Println(listener.Addr().String())
	activities := make([]activity, 200)
	for i := range activities {
		activities[i] = activity{ID: fmt.Sprintf("event-%d", i), Title: strings.Repeat("x", 512)}
	}
	server := http.Server{ReadHeaderTimeout: 5 * time.Second, Handler: http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		cookie, err := r.Cookie("joinpal_session")
		if err != nil {
			w.WriteHeader(400)
			return
		}
		time.Sleep(250 * time.Millisecond)
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]any{"user": map[string]string{"id": cookie.Value}, "events": activities})
	})}
	return server.Serve(listener)
}

func main() {
	mock := flag.Bool("calibration-server", false, "run the loopback-only calibration server")
	flag.Parse()
	var err error
	if *mock {
		err = calibrationServer()
	} else {
		var p plan
		err = json.NewDecoder(io.LimitReader(os.Stdin, 32<<20)).Decode(&p)
		if err == nil {
			err = execute(p)
		}
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "PF-01 driver:", err)
		os.Exit(1)
	}
}
