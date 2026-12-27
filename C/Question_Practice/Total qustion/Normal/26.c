#include <stdio.h>

int main()
{
    // 112357
    int n = 5;
    int a = 0;
    int b = 1;
    int sum;

    for (int i = 1; i <= n; i++)
    {
        printf("%d\n", b);
        sum = a + b;
        a = b;
        b = sum;
    }

    return 0;
}